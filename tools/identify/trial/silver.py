#!/usr/bin/env python3
"""Reviewed records as a "silver" answer key, to compare cost and accuracy of models at scale (not the gold trial).

  silver.py make OUTDIR [--n 100] [--seed 65] [--min-mentions 3]
      picks reviewed records, writes OUTDIR/inputs/<record>.json and OUTDIR/truth.json
  silver.py run OUTDIR ARM [ARM ...] [--workers 4]
      runs the named arms one after another (results in OUTDIR/runs/<arm>/; finished biographies are skipped), then scores
      arms: openai-low openai-mid openai-high google-low google-mid google-high anthropic-low anthropic-mid anthropic-high anthropic-top
  silver.py score OUTDIR RUNDIR [RUNDIR ...]
      scores each run directory against OUTDIR/truth.json; writes OUTDIR/scores.tsv (one row per run and mention)

The key: in a reviewed record, the words of the other party of a relation (the untyped Arabic <desc>) or the
<persName ref> inside an event, with the ID the reviewer gave. Only words that occur in the entry's text are used.
Run the models with `run_identify.py --without reverse`: the reverse tool reads the reviewed records and would
give answers away. The inputs carry no reverse list for the same reason. The ten biographies of the trial and
the biography of the smoke test are never picked.
"""
import os, sys, re, json, glob, random, argparse, collections, csv
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
EXCLUDE = {'AIND-D05781', 'AIND-D10588', 'AIND-D13736', 'AIND-D01906', 'AIND-D02041', 'AIND-D09429', 'AIND-D13694',
           'AIND-D00974', 'AIND-D06861', 'AIND-D09431', 'AIND-D08057'}
ARMS = {'openai-low': ('openai', 'gpt-6-luna'), 'openai-mid': ('openai', 'gpt-6.2-sol'), 'openai-high': ('openai', 'gpt-6.2-astra'),
        'google-low': ('google', 'gemini-3.5-flash-lite'), 'google-mid': ('google', 'gemini-3.8-flash'), 'google-high': ('google', 'gemini-4-argon'),
        'anthropic-low': ('anthropic', 'claude-haiku-5-5'), 'anthropic-mid': ('anthropic', 'claude-sonnet-5-5'),
        'anthropic-high': ('anthropic', 'claude-opus-5-5'), 'anthropic-top': ('anthropic', 'claude-fable-5-2'),
        'google-high2': ('google', 'gemini-4-carbon')}
REL = re.compile(r'<relation\b([^>]*)>(.*?)</relation>', re.S)
EV = re.compile(r'<event\b([^>]*)>(.*?)</event>', re.S)
PN = re.compile(r'<persName\b([^>]*)>(.*?)</persName>', re.S)
at = lambda s, k: (re.search(r'\b%s="([^"]*)"' % k, s) or [None, ''])[1]
strip = lambda s: re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', s)).strip()


def pairs(repo):
    """{record: [(words, target, role)]} from the reviewed records."""
    out = collections.defaultdict(list)
    for f in glob.glob(os.path.join(repo, 'Individuals', '*', '*.xml')):
        rid = os.path.basename(f).split('_')[0]
        body = open(f, encoding='utf-8').read().split('<respStmt')[0]
        for a, inner in REL.findall(body):
            act = [x.lstrip('#') for x in at(a, 'active').split()]; pas = [x.lstrip('#') for x in at(a, 'passive').split()]
            others = [x for x in act + pas + [x.lstrip('#') for x in at(a, 'mutual').split()] if x != rid]
            m = re.search(r'<desc xml:lang="ar">(.*?)</desc>', inner, re.S)
            if not m or len(others) != 1:
                continue
            sub = at(a, 'subtype') or at(a, 'type')
            role = f'{sub} of the subject' if rid in pas else f'the subject is {sub} of this person' if rid in act else sub
            out[rid].append((strip(m[1]), others[0], role))
        for a, inner in EV.findall(body):
            for pa, pw in PN.findall(inner):
                t = at(pa, 'ref').lstrip('#')
                if t and t != rid:
                    out[rid].append((strip(pw), t, 'named in an event'))
    return out


def make(a):
    import aind_names as A, make_input
    from toolbox import Toolbox
    tb = Toolbox(); ix = tb.ix
    cand = {}
    for rid, ps in pairs(A.REPO).items():
        if rid in EXCLUDE or rid not in ix.pos:
            continue
        text = re.sub(r'\s+', ' ', ix.read(rid)).strip()
        by = collections.defaultdict(set)
        for w, t, role in ps:
            if w and w in text:
                by[w].add((t, role))
        ms = [(w, min(v)) for w, v in by.items() if len({t for t, _ in v}) == 1]             # one target per wording
        ms = [(w, tr) for w, tr in ms if not any(w != w2 and w in w2 for w2, _ in ms)]          # no wording inside another
        if len(ms) >= a.min_mentions:
            cand[rid] = (text, sorted(ms, key=lambda x: (text.find(x[0]), x[0])))
    ids = sorted(cand, key=lambda r: (len(cand[r][0]), r))      # ties by ID: the same pick on every machine
    rnd = random.Random(a.seed); third = len(ids) // 3; picked = []
    for k, part in enumerate((ids[:third], ids[third:2 * third], ids[2 * third:])):               # by length of the entry
        want = a.n // 3 + (1 if k < a.n % 3 else 0)
        picked += rnd.sample(part, min(want, len(part)))
    os.makedirs(os.path.join(a.outdir, 'inputs'), exist_ok=True)
    for old in glob.glob(os.path.join(a.outdir, 'inputs', '*.json')):                  # inputs of an earlier pick
        os.rename(old, old + '.old')
    truth, n = {}, 0
    for rid in sorted(picked):
        text, ms = cand[rid]
        mentions = [{'id': f'm{i}', 'quote': w, 'role': role} for i, (w, (t, role)) in enumerate(ms, 1)]
        inp = make_input.build(tb, rid, mentions, text)
        inp['reverse'] = []                                   # from the reviewed records: would give answers away
        if inp['not_marked']:
            continue
        json.dump(inp, open(os.path.join(a.outdir, 'inputs', rid + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        truth[rid] = {f'm{i}': t for i, (w, (t, role)) in enumerate(ms, 1)}; n += len(ms)
    json.dump({'seed': a.seed, 'n': a.n, 'min_mentions': a.min_mentions, 'eligible': len(cand), 'truth': truth},
              open(os.path.join(a.outdir, 'truth.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    cls = collections.Counter('entry' if t.startswith('AIND') else 'no number' if t == 'NEEDID' else 'registry only'
                              for d in truth.values() for t in d.values())
    chars = [len(cand[r][0]) for r in truth]
    import hashlib
    sig = hashlib.sha1(json.dumps(truth, sort_keys=True).encode()).hexdigest()[:8]
    print(f'signature {sig}; eligible records {len(cand)}; picked {len(truth)}; mentions {n}; truth {dict(cls)}; '
          f'entry length min {min(chars)} median {sorted(chars)[len(chars) // 2]} max {max(chars)}')


def cost(provider, model, usage, prices):
    p = prices.get(model)
    if not p:
        return None
    tot = 0.0
    for u in usage or []:
        if provider == 'openai':
            d = u.get('input_tokens_details') or {}
            cr, cw = d.get('cached_tokens', 0), d.get('cache_write_tokens', 0)
            fresh, out = u.get('input_tokens', 0) - cr - cw, u.get('output_tokens', 0)
        elif provider == 'anthropic':
            cr, cw = u.get('cache_read_input_tokens', 0), u.get('cache_creation_input_tokens', 0)
            fresh, out = u.get('input_tokens', 0), u.get('output_tokens', 0)
        else:
            cr, cw = u.get('cachedContentTokenCount', 0), 0
            fresh, out = u.get('promptTokenCount', 0) - cr, u.get('candidatesTokenCount', 0) + u.get('thoughtsTokenCount', 0)
        tot += (fresh * p['input'] + cr * p['cache_read'] + cw * p['cache_write'] + out * p['output']) / 1e6 * (0.5 if u.get('batch') else 1)
    return tot


def outcome(truth, r):
    v = (r or {}).get('verdict')
    has = truth.startswith('AIND')
    if v is None:
        return 'no_answer'
    if v == 'identified':
        return 'correct_link' if r.get('id') == truth else 'WRONG_LINK'
    if v == 'undetermined':
        return 'abstained'
    if v in ('not_found', 'out_of_scope'):
        return 'missed_entry' if has else 'correct_no_entry'
    return 'other'


def score(a):
    from results import conclusions
    T = json.load(open(os.path.join(a.outdir, 'truth.json'), encoding='utf-8'))['truth']
    prices = json.load(open(os.path.join(HERE, 'prices.json'), encoding='utf-8'))
    rows = []; print('run | records | mentions | correct link | WRONG LINK | missed entry | abstained | correct no-entry | no answer | '
                     'accuracy | wrong links per 100 | calls/mention | USD | USD per mention')
    for rd in a.runs:
        c = collections.Counter(); usd = 0.0; calls = 0; nrec = 0; priced = True; label = os.path.basename(rd.rstrip('/'))
        for rid, tr in T.items():
            p = os.path.join(rd, rid + '.json')
            if not os.path.exists(p):
                continue
            d = json.load(open(p, encoding='utf-8')); nrec += 1; calls += d.get('n_calls', 0)
            prov = d['provenance']; x = cost(prov['provider'], prov['model_requested'], d.get('usage'), prices)
            priced = priced and x is not None; usd += x or 0
            con = conclusions(d)
            for mid, t in tr.items():
                h = (con.get(mid) or {}).get('head')
                o = outcome(t, h); c[o] += 1
                rows.append({'run': label, 'model': prov['model_requested'], 'record': rid, 'mention': mid, 'truth': t, 'outcome': o,
                             'verdict': (h or {}).get('verdict', ''), 'id': (h or {}).get('id', ''), 'certainty': (h or {}).get('certainty', ''),
                             'record_usd': round(x, 5) if x is not None else '', 'record_mentions': len(tr)})
        n = sum(c.values()) or 1
        ok = c['correct_link'] + c['correct_no_entry']
        print(' | '.join(str(v) for v in (label, nrec, n, c['correct_link'], c['WRONG_LINK'], c['missed_entry'], c['abstained'],
              c['correct_no_entry'], c['no_answer'] + c['other'], f'{ok / n:.3f}', f"{100 * c['WRONG_LINK'] / n:.1f}", f'{calls / n:.1f}',
              f'{usd:.2f}' if priced else 'no price', f'{usd / n:.4f}' if priced else '')))
    print('\nidentified, by certainty: run | certainty | identified | correct | WRONG | wrong per 100')
    by = collections.Counter()
    for r in rows:
        if r['verdict'] == 'identified':
            by[(r['run'], r['certainty'] or '-', r['outcome'])] += 1
    for run, cert in sorted({k[:2] for k in by}):
        ok, bad = by[(run, cert, 'correct_link')], by[(run, cert, 'WRONG_LINK')]
        print(f'{run} | {cert} | {ok + bad} | {ok} | {bad} | {100 * bad / (ok + bad):.1f}')
    with open(os.path.join(a.outdir, 'scores.tsv'), 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]) if rows else ['run'], delimiter='\t'); w.writeheader(); w.writerows(rows)


def run(a):
    import subprocess
    T = json.load(open(os.path.join(a.outdir, 'truth.json'), encoding='utf-8'))['truth']
    recs = sorted(T)                                                                  # only the picked records, whatever else lies in the folder
    if a.open_after:                                    # only the records with a mention on which two finished arms do not agree
        from results import conclusions
        x, y = a.open_after
        def head(arm, rid, mid):
            p = os.path.join(a.outdir, 'runs', arm, rid + '.json')
            return ((conclusions(json.load(open(p, encoding='utf-8'))).get(mid) or {}).get('head') or {}) if os.path.exists(p) else {}
        def settled(rid, mid):
            h, k = head(x, rid, mid), head(y, rid, mid)
            none = ('not_found', 'out_of_scope')
            return (h.get('verdict') == 'identified' == k.get('verdict') and h.get('id') == k.get('id')) or \
                   (h.get('verdict') in none and k.get('verdict') in none)
        recs = [r for r in recs if not all(settled(r, m) for m in T[r])]
        print(f'records with a mention on which {x} and {y} do not agree: {len(recs)} of {len(T)} '
              f'({sum(len(T[r]) for r in recs)} mentions)', flush=True)
    inputs = [os.path.join(a.outdir, 'inputs', r + '.json') for r in recs]
    suffix = ''
    if a.open_after and a.open_mentions:                # hand over only the mentions that are still open
        suffix = '-open'; os.makedirs(os.path.join(a.outdir, 'inputs_open'), exist_ok=True); kept = 0
        for i, r in enumerate(recs):
            inp = json.load(open(inputs[i], encoding='utf-8'))
            keep = {m for m in T[r] if not settled(r, m)}; kept += len(keep)
            for m in inp['mentions']:
                if m['id'] not in keep:
                    inp['text'] = inp['text'].replace(f"⟦{m['id']}⟧", '').replace(f"⟦/{m['id']}⟧", '')
            inp['mentions'] = [m for m in inp['mentions'] if m['id'] in keep]
            inp['presearch'] = {k: v for k, v in inp['presearch'].items() if k in keep}
            inputs[i] = os.path.join(a.outdir, 'inputs_open', r + '.json')
            json.dump(inp, open(inputs[i], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(f'only the open mentions are handed over: {kept}', flush=True)
    for arm in a.arms:
        prov, model = ARMS[arm]
        print(f'=== {arm}: {model}, {len(inputs)} biographies ===', flush=True)
        subprocess.run([sys.executable, os.path.join(HERE, 'run_identify.py'), '--provider', prov, '--model', model, '--label', arm + suffix,
                        '--out', os.path.join(a.outdir, 'runs', arm + suffix), '--without', 'reverse', '--workers', str(a.workers)] + inputs)
    a.runs = [os.path.join(a.outdir, 'runs', x) for x in sorted(os.listdir(os.path.join(a.outdir, 'runs')))]
    print('--- scores (paste this back) ---'); score(a)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    m = sub.add_parser('make'); m.add_argument('outdir'); m.add_argument('--n', type=int, default=100)
    m.add_argument('--seed', type=int, default=65); m.add_argument('--min-mentions', type=int, default=3)
    r = sub.add_parser('run'); r.add_argument('outdir'); r.add_argument('arms', nargs='+', choices=sorted(ARMS)); r.add_argument('--workers', type=int, default=4)
    r.add_argument('--open-mentions', action='store_true', help='with --open-after: hand over only the open mentions of each record (results in runs/<arm>-open)')
    r.add_argument('--open-after', nargs=2, metavar='ARM', help='run only the records on which these two finished arms do not agree on every mention')
    s = sub.add_parser('score'); s.add_argument('outdir'); s.add_argument('runs', nargs='+')
    a = ap.parse_args()
    {'make': make, 'run': run, 'score': score}[a.cmd](a)
