#!/usr/bin/env python3
"""Score the runs against the adjudicated truth (design v5, sec. 7.3 – 7.5).

  score.py --inputs INPUTS --run A=runs/A --run B=runs/B --run C=runs/C [--baseline runs/current]
           --adjudication trial/adjudication [--close 2] [--out trial/scores.md]

Rules fixed in the design: a mention without a ruling is not counted; a sampled unanimous mention counts
1/rate times; the comparison with the current pipeline uses only the mentions the current pipeline picked
up; the comparison among the runs uses every mention. Counts below are weighted.

Outcome of one answer against the truth:
  truth identified X    identified X = correct_link | identified Y = WRONG_LINK | not_found / out_of_scope = missed_entry
                        | undetermined = abstained | extraction_error = wrongly_rejected
  truth undetermined    undetermined = correct_abstention | identified = WRONG_LINK (overreach) | other = wrong_class
  truth not_found       not_found = correct | identified = WRONG_LINK | out_of_scope = wrong_class | undetermined = abstained
  truth out_of_scope    out_of_scope = correct | identified = WRONG_LINK | not_found = wrong_class | undetermined = abstained
  truth extraction_error  extraction_error = correct | identified = WRONG_LINK | other = wrong_class
A run that gave no usable answer for a mention scores no_answer; it stays in the denominators.

--close N: two runs are "close" on a count when they differ by at most N (design 7.5; to be fixed by the
principal investigator before the counts are seen).
"""
import os, sys, csv, json, argparse, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from results import parse_runs, load_run, load_inputs, conclusions, key, VERDICTS


def read_truth(prefix):
    keyfile = json.load(open(prefix + '.key.json', encoding='utf-8'))
    pop = json.load(open(prefix + '.population.json', encoding='utf-8'))
    truth, bad = {}, []
    for r in csv.DictReader(open(prefix + '.tsv', encoding='utf-8', newline=''), delimiter='\t'):
        who = (r['record'], r['mention'])
        ch, tv, ti = (r.get('choose') or '').strip(), (r.get('truth_verdict') or '').strip(), (r.get('truth_id') or '').strip()
        if ch:
            k = keyfile.get(f'{who[0]} {who[1]} {ch}')
            if not k or k['key'] == 'no_answer':
                bad.append(f'{who}: option {ch} cannot be chosen'); continue
            v, _, i = k['key'].partition(' '); truth[who] = (v, i or None)
        elif tv:
            if tv not in VERDICTS or (tv == 'identified') != bool(ti):
                bad.append(f'{who}: truth_verdict / truth_id not usable ({tv!r}, {ti!r})'); continue
            truth[who] = (tv, ti or None)
    return truth, pop, bad


def outcome(c, truth):
    tv, ti = truth
    if c is None:
        return 'no_answer'
    v, i = c['verdict'], c.get('id')
    if v == 'identified':
        return 'correct_link' if (tv == 'identified' and i == ti) else 'WRONG_LINK'
    if tv == 'identified':
        return {'not_found': 'missed_entry', 'out_of_scope': 'missed_entry', 'undetermined': 'abstained',
                'extraction_error': 'wrongly_rejected'}[v]
    if v == tv:
        return 'correct_abstention' if v == 'undetermined' else 'correct_' + v
    return 'abstained' if v == 'undetermined' else 'wrong_class'


def pctl(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(q * (len(xs) - 1))))] if xs else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--inputs', required=True); ap.add_argument('--run', action='append', required=True)
    ap.add_argument('--baseline'); ap.add_argument('--adjudication', required=True)
    ap.add_argument('--close', type=float, default=None); ap.add_argument('--out')
    a = ap.parse_args()
    inputs, runs = load_inputs(a.inputs), parse_runs(a.run)
    if a.baseline:
        runs['current'] = load_run(a.baseline)
    truth, pop, bad = read_truth(a.adjudication)
    weight = {(p['record'], p['mention']): p['weight'] for p in pop['mentions'] if p['selected']}
    in_current = {(p['record'], p['mention']) for p in pop['mentions'] if p['in_current']}
    stratum = {(p['record'], p['mention']): p['stratum'] for p in pop['mentions']}
    unruled = [w for w in weight if w not in truth]
    concl = {lab: {rid: conclusions(run.get(rid)) for rid in inputs} for lab, run in runs.items()}
    pre = {(rid, m): {c['id'] for c in cands} for rid, inp in inputs.items() for m, cands in inp['presearch'].items()}
    L = ['# Identification trial: scores', '',
         f"Mentions: {len(pop['mentions'])}; in the sheet: {len(weight)}; ruled: {len(truth)}; without a ruling (not counted): {len(unruled)}.",
         f"Unanimous mentions were sampled at rate {pop['rate']} (seed {pop['seed']}) and count {1 / pop['rate']:.2f} times.", '']
    if bad:
        L += ['Rows of the sheet that could not be read:'] + ['- ' + b for b in bad] + ['']
    table, per = {}, {}
    for lab in runs:
        cnt, cnt_base = collections.Counter(), collections.Counter()
        reached = read_wrong = via_ok = via_all = 0
        for who, t in truth.items():
            rid, mid = who
            if lab == 'current' and who not in in_current:
                continue
            c = concl[lab][rid].get(mid); o = outcome(c, t); w = weight[who]
            cnt[o] += w
            if who in in_current:
                cnt_base[o] += w
            if c and c['via_same_as']:
                via_all += w; via_ok += w * (o.startswith('correct'))
            if t[0] == 'identified' and lab != 'current':
                was_read = any(x.get('tool') == 'read' and (x.get('args') or {}).get('id') == t[1]
                               for x in runs[lab].get(rid, {}).get('tool_log') or [])
                if o == 'correct_link' and t[1] not in pre.get(who, ()):
                    reached += w
                if o != 'correct_link' and was_read:
                    read_wrong += w
        res = [runs[lab].get(rid) or {} for rid in inputs]
        nm = [len(inputs[rid]['mentions']) for rid in inputs]
        calls = [r.get('n_calls', 0) / max(1, n) for r, n in zip(res, nm)]
        tok = lambda r, *names: sum(sum(u.get(n, 0) or 0 for n in names) for u in r.get('usage') or [])
        per[lab] = {'cnt': cnt, 'base': cnt_base, 'reached': reached, 'read_wrong': read_wrong, 'via': (via_ok, via_all),
                    'failures': sum(1 for r in res if r.get('failure') or not r.get('answer')),
                    'problems': sum(1 for r in res if r.get('problems')),
                    'calls_mean': sum(calls) / max(1, len(calls)), 'calls_p95': pctl(calls, .95),
                    'refused': sum(r.get('n_refused', 0) for r in res), 'seconds': sum(r.get('seconds', 0) for r in res),
                    'tok_in': sum(tok(r, 'input_tokens', 'promptTokenCount') for r in res),
                    'tok_out': sum(tok(r, 'output_tokens', 'candidatesTokenCount', 'thoughtsTokenCount') for r in res)}
    labs = list(runs)
    rows = [('correct link', lambda p: p['cnt']['correct_link']),
            ('WRONG LINK (measure 1)', lambda p: p['cnt']['WRONG_LINK']),
            ('entry exists, answered not_found / out_of_scope (2)', lambda p: p['cnt']['missed_entry']),
            ('abstained (undetermined) where the truth was decided', lambda p: p['cnt']['abstained']),
            ('correct abstention (3)', lambda p: p['cnt']['correct_abstention']),
            ('correct not_found', lambda p: p['cnt']['correct_not_found']),
            ('correct out_of_scope', lambda p: p['cnt']['correct_out_of_scope']),
            ('correct extraction_error', lambda p: p['cnt']['correct_extraction_error']),
            ('wrong class among the non-links (10)', lambda p: p['cnt']['wrong_class']),
            ('person wrongly rejected as extraction_error (10)', lambda p: p['cnt']['wrongly_rejected']),
            ('no answer', lambda p: p['cnt']['no_answer']),
            ('correct via same_as_mention / all via same_as_mention (15)', lambda p: f"{p['via'][0]:.1f} / {p['via'][1]:.1f}"),
            ('correct link not in the pre-search (16)', lambda p: p['reached']),
            ('read the right entry, answered otherwise (16)', lambda p: p['read_wrong']),
            ('biographies failed or without a usable answer', lambda p: p['failures']),
            ('biographies whose answer had problems', lambda p: p['problems']),
            ('tool calls per mention, mean / 95th percentile (5)', lambda p: f"{p['calls_mean']:.1f} / {p['calls_p95']:.1f}"),
            ('tool calls refused at the limit', lambda p: p['refused']),
            ('seconds, total', lambda p: p['seconds']),
            ('tokens in / out (as reported)', lambda p: f"{p['tok_in']} / {p['tok_out']}")]
    f = lambda x: f'{x:.1f}' if isinstance(x, float) else str(x)
    L += ['## All ruled mentions', '', '| | ' + ' | '.join(labs) + ' |', '|---|' + '---|' * len(labs)]
    L += ['| ' + name + ' | ' + ' | '.join(f(fn(per[l])) for l in labs) + ' |' for name, fn in rows]
    L += ['', '(The column `current` covers only the mentions the current pipeline picked up.)', '']
    tr = [who for who, t in truth.items() if t[0] == 'identified']
    had = sum(weight[w] for w in tr if truth[w][1] in pre.get(w, ()))
    L += [f"Pre-search (11): the right entry was among the candidates for {had:.1f} of {sum(weight[w] for w in tr):.1f} mentions that have an entry.", '']
    un = [w for w in truth if stratum[w] == 'unanimous']
    first = next(l for l in labs if l != 'current')
    un_wrong = sum(1 for w in un if not outcome(concl[first][w[0]].get(w[1]), truth[w]).startswith('correct'))
    L += [f"Unanimous and wrong (9): {un_wrong} of {len(un)} sampled unanimous mentions.", '']
    passing = [l for l in labs if l != 'current']
    if 'current' in runs:
        L += ['## Cut against the current pipeline (design 7.5)', '',
              'Correct links on the mentions the current pipeline picked up:', '',
              '| ' + ' | '.join(labs) + ' |', '|' + '---|' * len(labs),
              '| ' + ' | '.join(f(per[l]['base']['correct_link']) for l in labs) + ' |', '']
        cut = per['current']['base']['correct_link']
        passing = [l for l in passing if per[l]['base']['correct_link'] >= cut]
        L += [f"Runs at or above the current pipeline ({cut:.1f}): {', '.join(passing) or 'none'}.", '']
    L += ['## Order (design 7.5)', '']
    if not passing:
        L += ['No run passes the cut: go on with the current pipeline plus the tools.']
    elif a.close is None:
        L += ['--close was not given, so no order is proposed. Fix the threshold first, then run again.']
    else:
        def order(ls):
            ls = sorted(ls, key=lambda l: (per[l]['cnt']['WRONG_LINK'], per[l]['cnt']['missed_entry'], per[l]['calls_mean']))
            best = ls[0]
            tied = [l for l in ls if per[l]['cnt']['WRONG_LINK'] - per[best]['cnt']['WRONG_LINK'] <= a.close]
            if len(tied) > 1:
                tied.sort(key=lambda l: (per[l]['cnt']['missed_entry'], per[l]['calls_mean']))
                b2 = tied[0]
                t2 = [l for l in tied if per[l]['cnt']['missed_entry'] - per[b2]['cnt']['missed_entry'] <= a.close]
                why = 'wrong links are close; fewest missed entries' if len(t2) == 1 else \
                    'wrong links and missed entries are close; the cost decides (tool calls shown here; prices are for a person to compare)'
                return tied[0], why
            return best, 'fewest wrong links'
        main_run, why = order(passing)
        L += [f'Main: **{main_run}** ({why}; "close" = within {a.close:g}).']
        rest = [l for l in passing if l != main_run]
        if rest:
            second, why2 = order(rest)
            L += [f'Verifier: **{second}** ({why2}).']
    L += ['', 'Ten biographies show the kinds of error, large differences, the order of magnitude of the cost and gaps in the '
              'guideline. They do not settle a close contest (design 7.5).']
    text = '\n'.join(L) + '\n'
    if a.out:
        open(a.out, 'w', encoding='utf-8').write(text)
    print(text)


if __name__ == '__main__':
    main()
