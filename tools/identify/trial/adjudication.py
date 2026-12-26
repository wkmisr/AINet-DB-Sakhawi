#!/usr/bin/env python3
"""Make the blind adjudication sheet (design v5, sec. 7.1 step 4, and 7.3).

  adjudication.py --inputs INPUTS --run A=runs/A --run B=runs/B --run C=runs/C [--baseline runs/current]
                  --rate 0.3333 --seed 1129 --out trial/adjudication

Writes OUT.tsv (for the adjudicator), OUT.key.json (who gave which option; not for the adjudicator) and
OUT.population.json (every mention with its stratum and weight; the scorer needs it).

- A mention on which the runs (and the current pipeline, where it has the mention) do not all reach the same
  conclusion is always in the sheet (stratum "differs", weight 1).
- A mention on which all agree is in the sheet with probability --rate (stratum "unanimous", weight 1/rate).
  --rate and --seed are to be fixed by the principal investigator before anyone looks at the results.
- The options are shuffled and carry no vendor names. The adjudicator either writes the number of the right
  option in `choose`, or fills `truth_verdict` (identified / undetermined / not_found / out_of_scope /
  extraction_error) and, for identified, `truth_id`. `undetermined` is a correct answer where the text does
  not decide.
"""
import os, sys, csv, json, random, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from results import parse_runs, load_run, load_inputs, conclusions, key

COLS = ['record', 'mention', 'words', 'role', 'stratum', 'option_1', 'option_2', 'option_3', 'option_4',
        'choose', 'truth_verdict', 'truth_id', 'note']


def describe(c, heads):
    if c is None:
        return 'no answer'
    h = c['head']; s = key(c)
    if c.get('id') and heads.get(c['id']):
        s += ' | ' + heads[c['id']][:120]
    if h.get('registry_id'):
        s += ' | registry ' + h['registry_id']
    if h.get('ground'):
        s += ' | ground: ' + h['ground']
    if h.get('candidates'):
        s += ' | candidates: ' + ', '.join(x.get('id', '') for x in h['candidates'])
    ev = '; '.join(f"{e.get('entry')}: «{e.get('quote')}»" for e in (h.get('evidence') or [])[:3])
    return s + (' | ' + ev if ev else '') + (' | note: ' + h['note'] if h.get('note') else '')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--inputs', required=True); ap.add_argument('--run', action='append', required=True)
    ap.add_argument('--baseline'); ap.add_argument('--rate', type=float, required=True)
    ap.add_argument('--seed', type=int, required=True); ap.add_argument('--out', required=True)
    a = ap.parse_args()
    inputs, runs = load_inputs(a.inputs), parse_runs(a.run)
    base = load_run(a.baseline) if a.baseline else {}
    heads = {}
    for inp in inputs.values():
        for cands in inp['presearch'].values():
            heads.update({c['id']: c['heading'] for c in cands})
    for run in list(runs.values()) + [base]:
        for res in run.values():
            for x in res.get('tool_log') or []:
                r = x.get('result')
                for h in (r if isinstance(r, list) else r.get('hits', []) if isinstance(r, dict) and 'hits' in r else [r] if isinstance(r, dict) else []):
                    if isinstance(h, dict) and h.get('id') and h.get('heading'):
                        heads[h['id']] = h['heading']
    rng = random.Random(a.seed)
    rows, keyfile, population = [], {}, []
    for rid in sorted(inputs):
        concl = {lab: conclusions(run.get(rid)) for lab, run in runs.items()}
        bc = conclusions(base.get(rid))
        for m in inputs[rid]['mentions']:
            mid = m['id']
            given = {lab: concl[lab].get(mid) for lab in runs}
            if mid in bc:
                given['current'] = bc[mid]
            groups = {}
            for lab, c in given.items():
                groups.setdefault(key(c), []).append(lab)
            stratum = 'differs' if len(groups) > 1 else 'unanimous'
            selected = stratum == 'differs' or rng.random() < a.rate
            population.append({'record': rid, 'mention': mid, 'stratum': stratum, 'selected': selected,
                               'weight': 1.0 if stratum == 'differs' else (1.0 / a.rate if selected else 0.0),
                               'in_current': mid in bc})
            if not selected:
                continue
            opts = list(groups); rng.shuffle(opts)
            row = {'record': rid, 'mention': mid, 'words': m['quote'], 'role': m.get('role', ''), 'stratum': stratum}
            for n, k in enumerate(opts[:4], 1):
                first = next(c for lab, c in given.items() if key(c) == k)
                row[f'option_{n}'] = describe(first, heads)
                keyfile[f'{rid} {mid} {n}'] = {'key': k, 'labels': groups[k]}
            rows.append(row)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out + '.tsv', 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, COLS, delimiter='\t', restval=''); w.writeheader(); w.writerows(rows)
    json.dump(keyfile, open(a.out + '.key.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump({'rate': a.rate, 'seed': a.seed, 'runs': sorted(runs), 'baseline': bool(a.baseline), 'mentions': population},
              open(a.out + '.population.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    n = len(population); d = sum(1 for p in population if p['stratum'] == 'differs')
    print(f'{n} mentions: {d} differ (all in the sheet), {n - d} unanimous ({len(rows) - d} sampled at rate {a.rate}, seed {a.seed})')


if __name__ == '__main__':
    main()
