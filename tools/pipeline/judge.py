#!/usr/bin/env python3
"""A third, stronger model settles what the machines did not agree on, so that a person sees only questions of rule.

  judge.py relations --inputs OUT/inputs --a OUT/extract/O --b OUT/extract/K --model claude-fable-5-2 --out OUT/judge/relations [--workers N]
      one call per life, also where the two readers agree: differences, errors of the first reader, what both missed
  judge.py open      --identify OUT/identify --out OUT/judge/persons_open
      inputs with only the mentions that the main answer and the verifier do not agree on, or that are left undetermined;
      run them with tools/identify/trial/run_identify.py (label J, OUT/judge/persons)
  judge.py summary   --dir OUT
      settles by two of three; writes OUT/judge/persons.json and prints what is left (counts only)
  judge.py settle    --dir OUT [--fixes lists/NAME_fixes.json]
      writes OUT/identify/runs/HL_S_J: the main answers with what was settled put in (assemble.py --run HL_S_J). What two of
      three do not agree on stays without a number, unless the fixes file has it: "persons": {"<id>.m<n>": {"id", "cert", "why"}}
"""
import os, sys, re, json, csv, glob, time, argparse, datetime
HERE = os.path.dirname(os.path.abspath(__file__))
for p in ('../extract', '../identify/trial', '../identify', '.'):
    sys.path.insert(0, os.path.join(HERE, p))
from compare_readers import relations, compare   # noqa: E402
from extract_to_mentions import KIN              # noqa: E402,F401
TYPES = {'father', 'mother', 'son', 'daughter', 'brother', 'sister', 'grandfather', 'grandmother', 'grandson', 'paternal_uncle',
         'maternal_uncle', 'siblings_child', 'cousin', 'spouse', 'father-in-law', 'brother-in-law', 'relative', 'teacher', 'colleague',
         'companion', 'patron', 'predecessor', 'deputy', 'rival', 'mediator', 'other'}
NONE = ('not_found', 'out_of_scope')
sq = lambda s: re.sub(r'\s+', ' ', str(s or '')).strip()


def load(p):
    return json.load(open(p, encoding='utf-8'))


def listed(ans, pre):
    I = {i['n']: i.get('quote') for i in ans.get('items') or [] if isinstance(i, dict)}; I[0] = 'subject'
    return [f"{pre}{k}: {I.get(r['a'])} | {r['type']} | {I.get(r['b'])}" + (f" ({r['how']})" if r.get('how') else '')
            for k, r in enumerate(ans.get('relations') or [], 1) if r.get('type') != 'source']


def message(inp, a, b, diff):
    d = [f"{n}. {x['kind'].replace('only_a', 'only the first').replace('only_b', 'only the second')}: "
         + ' / '.join(filter(None, [x.get('a') and 'first: ' + x['a'], x.get('b') and 'second: ' + x['b']])) for n, x in enumerate(diff, 1)]
    return '\n'.join([f"Record: {inp['record']}", '', 'Text:', inp['text'], '', 'First reader:', *(listed(a, 'r') or ['(none)']), '',
                      'Second reader:', *(listed(b, 's') or ['(none)']), '', 'Differences:', *(d or ['(none)'])])


def check(ans, inp, a, diff):
    if not isinstance(ans, dict):
        return ['not an object']
    out, t = [], sq(inp['text'])
    got = {x.get('n') for x in ans.get('differences') or [] if isinstance(x, dict)}
    out += [f'difference {n}: no entry' for n in range(1, len(diff) + 1) if n not in got]
    out += [f"difference {x.get('n')}: right must be first, second, both or neither" for x in ans.get('differences') or [] if x.get('right') not in ('first', 'second', 'both', 'neither')]
    keys = {x.split(':')[0] for x in listed(a, 'r')}
    for kind in ('errors', 'missed'):
        for x in ans.get(kind) or []:
            if kind == 'errors' and x.get('relation') not in keys:
                out.append(f"errors: {x.get('relation')} is no relation of the first reader")
            if x.get('problem') == 'not_relation':
                continue
            if x.get('type') not in TYPES:
                out.append(f"{kind}: type {x.get('type')} is not in the list")
            for k in 'ab':
                if x.get(k) != 'subject' and (not x.get(k) or sq(x[k]) not in t):
                    out.append(f"{kind}: {k} «{x.get(k)}» is not in the text word for word")
    return out


def cmd_relations(o):
    import run_extract as R
    from providers import PROVIDERS, safely
    from concurrent.futures import ThreadPoolExecutor
    system = R.system_prompt() + open(os.path.join(HERE, 'prompts', 'judge.system.md'), encoding='utf-8').read()
    os.makedirs(o.out, exist_ok=True); options = json.loads(o.options); sha = R.commit()

    def ask(f):
        inp = load(f); rid = inp['record']
        if os.path.exists(os.path.join(o.out, rid + '.json')) and not o.redo:
            return rid + ' skipped (result exists)'
        A = [os.path.join(d, rid + '.json') for d in (o.a, o.b)]
        if not all(map(os.path.exists, A)):
            return rid + ' FAILED: a reading is missing'
        a, b = (load(p).get('answer') or {'items': [], 'relations': []} for p in A)
        return inp, a, b, compare(relations(a, inp['text']), relations(b, inp['text']))

    def one(f):
        q = ask(f)
        if isinstance(q, str):
            return q
        inp, a, b, diff = q; rid = inp['record']; dest = os.path.join(o.out, rid + '.json')
        if o.dry_run:
            return message(inp, a, b, diff)
        prov, usage, t0, ans, problems, repaired = PROVIDERS['anthropic'](o.model, dict(options)), [], time.time(), None, [], False
        try:
            turn = prov.start(system, message(inp, a, b, diff), [])
            while True:
                usage.append(turn.get('usage', {}))
                try:
                    ans = R.parse_answer(turn['text']); problems = check(ans, inp, a, diff)
                except (ValueError, json.JSONDecodeError) as e:
                    ans, problems = None, [f'not JSON: {e}']
                if not problems or repaired:
                    break
                repaired = True
                turn = prov.nudge('Your answer cannot be used as it stands:\n- ' + '\n- '.join(problems[:20]) + '\nReturn the complete JSON object again, corrected, and nothing else.')
        except RuntimeError as e:
            return f'{rid} FAILED: {str(e)[:300]}'                    # no file: the next run tries again
        json.dump({'record': rid, 'diff': diff, 'first': listed(a, 'r'), 'answer': ans, 'problems': problems, 'usage': usage, 'seconds': round(time.time() - t0, 1),
                   'provenance': {'model_requested': o.model, 'model_reported': turn.get('model'), 'commit': sha,
                                  'date': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')}},
                  open(dest, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        n = lambda k: len((ans or {}).get(k) or [])
        return f"{rid} differences {len(diff)}, errors {n('errors')}, missed {n('missed')}, rule questions {n('rule_questions')}, problems left {len(problems)}"

    if o.batch and not o.dry_run:
        import batch
        qs = [q for q in map(ask, sorted(glob.glob(os.path.join(o.inputs, '*.json')))) if not isinstance(q, str)]
        batch.prefetch([lambda q=q: PROVIDERS['anthropic'](o.model, dict(options)).start(system, message(*q), []) for q in qs], o.out, o.redo)

    with ThreadPoolExecutor(o.workers) as ex:
        for line in ex.map(safely(one), sorted(glob.glob(os.path.join(o.inputs, '*.json')))[:1 if o.dry_run else None]):
            print(line, flush=True)


def agreement(identify):
    p = os.path.join(identify, 'verify', 'HL_S', 'agreement.tsv')
    return list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t')) if os.path.exists(p) else []


def is_open(r):
    if r['agree'] == 'two':
        return False
    v = [str(r[k]).split(' ')[0] for k in ('main', 'verifier')]
    return r['agree'] != 'yes' or any(x not in ('identified',) + NONE for x in v)


def cmd_open(o):
    from cascade import open_input
    by = {}
    for r in agreement(o.identify):
        if is_open(r):
            by.setdefault(r['record'], set()).add(r['mention'])
    os.makedirs(o.out, exist_ok=True)
    for rid, keep in by.items():
        json.dump(open_input(load(os.path.join(o.identify, 'inputs', rid + '.json')), keep), open(os.path.join(o.out, rid + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'{sum(map(len, by.values()))} open mentions in {len(by)} lives')


def said(s):
    v = str(s or '').split(' ')
    return 'none' if v[0] in NONE + ('none',) else v[1] if v[0] == 'identified' and len(v) > 1 else None


def cmd_summary(o):
    from results import load_run, conclusions
    J = load_run(os.path.join(o.dir, 'judge', 'persons')) if os.path.isdir(os.path.join(o.dir, 'judge', 'persons')) else {}
    out, left, n = {}, 0, 0
    for r in agreement(os.path.join(o.dir, 'identify')):
        if not is_open(r):
            continue
        n += 1; c = conclusions(J.get(r['record'])).get(r['mention']) if J.get(r['record']) else None
        j = None if not c else 'none' if c['verdict'] in NONE else c['id'] if c['verdict'] == 'identified' else None
        votes = [said(r['main']), said(r['verifier']), j]
        win = next((v for v in votes if v and votes.count(v) > 1), None)
        left += win is None
        out[f"{r['record']}.{r['mention']}"] = {'words': r['words'], 'main': r['main'], 'verifier': r['verifier'], 'judge': j, 'settled': win,
                                               'note': (c or {}).get('head', {}).get('note')}
    json.dump(out, open(os.path.join(o.dir, 'judge', 'persons.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    rel = [load(f) for f in glob.glob(os.path.join(o.dir, 'judge', 'relations', 'AIND-*.json'))]
    k = lambda x: sum(len((d['answer'] or {}).get(x) or []) for d in rel)
    print(f"人物：機械が割れた・決めなかった {n}、三つ目の判定で決まった {n - left}、残り {left}")
    print(f"関係：{len(rel)} 件の伝記、読みの食い違い {sum(len(d['diff']) for d in rel)}、直し {k('errors')}、二人とも落としたもの {k('missed')}、決まりの問い {k('rule_questions')}")


def cmd_settle(o):
    from results import load_run, conclusions
    fixed = (load(o.fixes) if o.fixes else {}).get('persons', {})
    P = load(os.path.join(o.dir, 'judge', 'persons.json')); J = load_run(os.path.join(o.dir, 'judge', 'persons'))
    src, dest = (os.path.join(o.dir, 'identify', 'runs', x) for x in ('HL_S', 'HL_S_J')); os.makedirs(dest, exist_ok=True)
    n = {}; todo = set(fixed)
    for f in sorted(glob.glob(os.path.join(src, '*.json'))):
        d = load(f); rid = os.path.basename(f)[:-5]; jc = conclusions(J.get(rid)); res = (d.get('answer') or {}).get('results') or []
        have = {r['mention'] for r in res}
        res += [{'mention': k.split('.')[1], 'verdict': 'not_found'} for k in fixed if k.startswith(rid + '.') and k.split('.')[1] not in have]
        for i, r in enumerate(res):
            k = f"{rid}.{r['mention']}"; p = P.get(k); c = jc.get(r['mention']); what = 'main'
            new = {**c['head'], 'mention': r['mention']} if c else None
            if k in fixed:
                x = fixed[k]; todo.discard(k); what = 'decided by W'
                r = {'mention': r['mention'], 'verdict': 'identified', 'id': x['id'], 'certainty': x.get('cert', 'high'), 'note': x['why']} if x.get('id') and not x['id'].startswith('TMP') else \
                    {'mention': r['mention'], 'verdict': 'not_found', 'registry_id': x['id'], 'certainty': x.get('cert', 'medium'), 'note': x['why']} if x.get('id') else \
                    {'mention': r['mention'], 'verdict': x['verdict'], 'note': x['why']}
            elif p and p['settled'] is None:
                what = 'left without a number'
                r = new if new and new['verdict'] in NONE else {'mention': r['mention'], 'verdict': 'undetermined', 'note': p.get('note')}
            elif p and p['settled'] != said(p['main']):
                what = 'changed'
                if new and p['settled'] == p['judge']:
                    r = new
                elif p['settled'] == 'none':
                    r = {'mention': r['mention'], 'verdict': 'not_found'}
                else:
                    r = {'mention': r['mention'], 'verdict': 'identified', 'id': p['settled'], 'certainty': 'medium'}
            elif p and new and new.get('registry_id') and not r.get('registry_id') and r['verdict'] in NONE:
                r = {**r, 'registry_id': new['registry_id'], 'certainty': new.get('certainty') or 'medium'}; what = 'registry row added'
            n[what] = n.get(what, 0) + 1; res[i] = r
        if d.get('answer'):
            d['answer']['results'] = res
        if isinstance(d.get('cascade'), dict) or rid in J:
            d['judge'] = (J.get(rid) or {}).get('provenance', {}).get('model_reported')
        json.dump(d, open(os.path.join(dest, rid + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(n, 'fixes without a mention:', sorted(todo))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    p = sp.add_parser('relations')
    for k in ('inputs', 'a', 'b', 'model', 'out'):
        p.add_argument('--' + k, required=True)
    p.add_argument('--workers', type=int, default=4); p.add_argument('--options', default='{"max_tokens": 32000}')
    p.add_argument('--redo', action='store_true'); p.add_argument('--dry-run', action='store_true')
    p.add_argument('--batch', action='store_true', help='the first calls go through the Batch API (half the price, slower)')
    p = sp.add_parser('open'); p.add_argument('--identify', required=True); p.add_argument('--out', required=True)
    p = sp.add_parser('summary'); p.add_argument('--dir', required=True)
    p = sp.add_parser('settle'); p.add_argument('--dir', required=True); p.add_argument('--fixes')
    o = ap.parse_args(); globals()['cmd_' + o.cmd](o)


if __name__ == '__main__':
    main()
