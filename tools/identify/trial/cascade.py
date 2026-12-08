#!/usr/bin/env python3
"""Two low-cost runs first; only the mentions on which they do not agree go to a third model (the "cascade"
measured on the silver set, notebook part 5, sec. 10).

  cascade.py open  --inputs INPUTS --low A=runs/A --low B=runs/B --out INPUTS_OPEN
      writes, for every biography with an open mention, an input that keeps only the open mentions
      (marks of the settled mentions are taken out of the text, as in silver.py --open-mentions)
  cascade.py merge --inputs INPUTS --low A=runs/A --low B=runs/B --upper runs/C --label A+B>C --out runs/AB_C
      writes one result per biography in the form of run_identify.py: settled mentions from the first low run,
      open mentions from the upper run. Usage and seconds of all three runs are summed, so that the
      result can be scored, priced and put in the blind sheet (adjudication.py, score.py) as one run.

A mention is settled when both low runs identify the same entry, or both answer not_found / out_of_scope
(they need not give the same one of the two). Everything else is open: one or both abstained, they
disagree, an answer is missing, or a run failed for the biography. same_as_mention is followed first.
"""
import os, sys, json, argparse, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from results import load_inputs, load_run, conclusions

NONE = ('not_found', 'out_of_scope')


def settled(cx, cy):
    """cx, cy: conclusions (results.conclusions) of one mention in the two low runs, or None."""
    if not cx or not cy:
        return False
    if cx['verdict'] == 'identified' == cy['verdict']:
        return cx['id'] == cy['id']
    return cx['verdict'] in NONE and cy['verdict'] in NONE


def split(inputs, x, y):
    """{record: (settled mention ids, open mention ids)}"""
    out = {}
    for rid, inp in inputs.items():
        cx, cy = conclusions(x.get(rid)), conclusions(y.get(rid))
        s = [m['id'] for m in inp['mentions'] if settled(cx.get(m['id']), cy.get(m['id']))]
        out[rid] = (s, [m['id'] for m in inp['mentions'] if m['id'] not in s])
    return out


def open_input(inp, keep):
    inp = json.loads(json.dumps(inp))
    for m in inp['mentions']:
        if m['id'] not in keep:
            inp['text'] = inp['text'].replace(f"⟦{m['id']}⟧", '').replace(f"⟦/{m['id']}⟧", '')
    inp['mentions'] = [m for m in inp['mentions'] if m['id'] in keep]
    inp['presearch'] = {k: v for k, v in inp['presearch'].items() if k in keep}
    inp['cascade'] = {'kept': sorted(keep, key=lambda s: int(s[1:]))}
    return inp


def two_lows(specs):
    if len(specs) != 2:
        sys.exit('give exactly two --low runs')
    return [(s.split('=', 1)[0], load_run(s.split('=', 1)[1])) for s in specs]


def cmd_open(a):
    inputs = load_inputs(a.inputs); (lx, x), (ly, y) = two_lows(a.low)
    parts = split(inputs, x, y)
    os.makedirs(a.out, exist_ok=True)
    n_open = n_all = n_rec = 0
    for rid, (s, o) in sorted(parts.items()):
        n_all += len(s) + len(o)
        if not o:
            continue
        n_rec += 1; n_open += len(o)
        json.dump(open_input(inputs[rid], set(o)), open(os.path.join(a.out, rid + '.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
    print(f'{lx} and {ly} agree on {n_all - n_open} of {n_all} mentions; '
          f'{n_open} open mentions in {n_rec} of {len(parts)} biographies written to {a.out}')


def cmd_merge(a):
    inputs = load_inputs(a.inputs); (lx, x), (ly, y) = two_lows(a.low)
    up = load_run(a.upper); parts = split(inputs, x, y)
    os.makedirs(a.out, exist_ok=True)
    count = collections.Counter()
    for rid, (s, o) in sorted(parts.items()):
        rx, ry, ru = x.get(rid) or {}, y.get(rid) or {}, up.get(rid) or {}
        cx, cu = conclusions(rx), conclusions(ru)
        res = []
        for m in inputs[rid]['mentions']:
            mid = m['id']
            if mid in s:
                r = dict(cx[mid]['head'], mention=mid); r.setdefault('note', ''); src = lx
            elif mid in cu:
                r = dict(cu[mid]['head'], mention=mid); src = 'upper'
            else:
                count['open, no answer from the upper run'] += 1; continue
            r['cascade'] = src; res.append(r); count[src] += 1
        if o and not ru:
            count['biographies with open mentions not run by the upper model'] += 1
        runs3 = [rx, ry] + ([ru] if o else [])
        rec = {'record': rid, 'label': a.label, 'answer': {'record': rid, 'results': res},
               'problems': sum((r.get('problems') or [] for r in runs3), []),
               'failure': '; '.join(r['failure'] for r in runs3 if r.get('failure')) or None,
               'tool_log': sum((r.get('tool_log') or [] for r in runs3), []),
               'n_calls': sum(r.get('n_calls', 0) for r in runs3), 'n_refused': sum(r.get('n_refused', 0) for r in runs3),
               'usage': sum((r.get('usage') or [] for r in runs3), []), 'seconds': round(sum(r.get('seconds', 0) for r in runs3), 1),
               'parts': [{'run': lab, 'provenance': r.get('provenance'), 'usage': r.get('usage') or []}
                         for lab, r in zip((lx, ly, 'upper'), runs3)],
               'cascade': {'settled': s, 'open': o},
               'provenance': {'provider': 'cascade', 'model_requested': a.label, 'parts': [lx, ly, a.upper]}}
        json.dump(rec, open(os.path.join(a.out, rid + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'{len(parts)} biographies; mentions from {lx}: {count[lx]}, from the upper run: {count["upper"]}; ' +
          '; '.join(f'{k}: {v}' for k, v in count.items() if k not in (lx, 'upper')))


def usd(rec, prices):
    """Cost of a merged result: the sum of its parts (silver.cost reads one provider's usage)."""
    from silver import cost
    total = 0.0
    for p in rec.get('parts') or []:
        prov = p.get('provenance') or {}
        x = cost(prov.get('provider'), prov.get('model_requested'), p.get('usage'), prices)
        if x is None:
            return None
        total += x
    return total


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    for name in ('open', 'merge'):
        p = sub.add_parser(name); p.add_argument('--inputs', required=True)
        p.add_argument('--low', action='append', required=True, help='LABEL=DIR, twice'); p.add_argument('--out', required=True)
        if name == 'merge':
            p.add_argument('--upper', required=True); p.add_argument('--label', required=True)
    a = ap.parse_args()
    {'open': cmd_open, 'merge': cmd_merge}[a.cmd](a)
