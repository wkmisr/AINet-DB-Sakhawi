#!/usr/bin/env python3
"""Turn the current pipeline's TEI records into a baseline run for the scoring (README, "現行工程の結果").

  align_current.py --inputs INPUTS --xml DIR_OR_FILES… --out runs/current [--report align_report.tsv]

For each biography in INPUTS it reads the record the current pipeline wrote (AIND-Dxxxxx_*.xml, in --xml),
takes every pair (Arabic words, ID) the record gives — the untyped Arabic <desc> of a relation with its one
other party, and each <persName ref> inside an event, as in silver.py — and matches the pairs to the
mentions of the input:

  1. the same words (after normalisation of the spelling: aind_names.norm)
  2. otherwise the mention's words inside the record's words, or the record's words inside the mention's,
     when only one pair fits
Several pairs on one mention with different IDs: the mention is left out and reported ("conflict").
A mention with no pair is left out: the current pipeline did not pick it up (README: the comparison with the
current pipeline uses only the mentions it picked up).

An ID becomes a verdict:
  AIND-D…                     identified (a merged or transfer heading is followed to its target)
  NEEDID, empty               undetermined
  TMP-P, wd: (no entry)       not_found, with registry_id; out_of_scope when the ID is on the out-of-scope list
                              (rows WK approved), or when the registry merges it into an entry: identified
  anything else               reported, left out

Every decision is written to --report (default OUT/align_report.tsv), one row per mention, for a person to
check before the scoring. The trial biographies are read here only through their records and inputs.
"""
import os, sys, re, csv, glob, json, argparse
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
from results import load_inputs
from silver import REL, EV, PN, at, strip
import aind_names as A


def pairs_of(path, rid):
    body = open(path, encoding='utf-8').read().split('<respStmt')[0]
    out = []
    for attrs, inner in REL.findall(body):
        act = [x.lstrip('#') for x in at(attrs, 'active').split()]; pas = [x.lstrip('#') for x in at(attrs, 'passive').split()]
        others = [x for x in act + pas + [x.lstrip('#') for x in at(attrs, 'mutual').split()] if x != rid]
        m = re.search(r'<desc xml:lang="ar">(.*?)</desc>', inner, re.S)
        if m and len(others) == 1:
            out.append((strip(m[1]), others[0], 'relation ' + (at(attrs, 'subtype') or at(attrs, 'type'))))
        elif m and not others:
            out.append((strip(m[1]), '', 'relation without other party'))
    for attrs, inner in EV.findall(body):
        for pa, pw in PN.findall(inner):
            t = at(pa, 'ref').lstrip('#')
            if t != rid:
                out.append((strip(pw), t, 'event ' + (at(attrs, 'type') or '')))
    return out


def match(quote, prs):
    q = A.norm(quote)
    same = [p for p in prs if A.norm(p[0]) == q]
    if same:
        return same, 'same words'
    part = [p for p in prs if p[0] and (q in A.norm(p[0]) or A.norm(p[0]) in q)]
    return part, 'words overlap'


def verdict(t, ix):
    if t.startswith('AIND-D'):
        r = ix.registry_row(t) or {}
        tgt = r.get('target') if r.get('status') in ('merged', 'transfer') else None
        return {'verdict': 'identified', 'id': tgt or t}, (f'{t} → {tgt}' if tgt else '')
    if t in ('', 'NEEDID', 'NEEDED'):
        return {'verdict': 'undetermined'}, ''
    if t.startswith(('TMP-P-', 'wd:Q')):
        r = ix.registry_row(t) or {}
        if r.get('status') == 'merged' and (r.get('target') or '').startswith('AIND-D'):
            return {'verdict': 'identified', 'id': r['target']}, f'{t} merged into {r["target"]}'
        if ix.out_of_scope_row(t):
            return {'verdict': 'out_of_scope', 'registry_id': t}, ''
        return {'verdict': 'not_found', 'registry_id': t}, ('' if r else f'{t} not in the registry')
    return None, f'{t}: not a person ID'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--inputs', required=True); ap.add_argument('--xml', nargs='+', required=True)
    ap.add_argument('--out', required=True); ap.add_argument('--report')
    a = ap.parse_args()
    inputs = load_inputs(a.inputs)
    files = []
    for x in a.xml:
        files += glob.glob(os.path.join(x, '**', 'AIND-D*.xml'), recursive=True) if os.path.isdir(x) else [x]
    by_rec = {os.path.basename(f).split('_')[0]: f for f in files}
    ix = A.Index(); ix.use_out_of_scope()
    os.makedirs(a.out, exist_ok=True)
    rows, n = [], {'matched': 0, 'left out': 0, 'records': 0}
    for rid, inp in sorted(inputs.items()):
        if rid not in by_rec:
            rows.append({'record': rid, 'mention': '', 'words': '', 'status': 'no record from the current pipeline'}); continue
        n['records'] += 1
        prs, res, used = pairs_of(by_rec[rid], rid), [], set()
        for m in inp['mentions']:
            hit, how = match(m['quote'], prs)
            ids = sorted({p[1] for p in hit})
            row = {'record': rid, 'mention': m['id'], 'words': m['quote'], 'record_words': ' | '.join(sorted({p[0] for p in hit})),
                   'record_id': ' '.join(ids), 'how': how if hit else '', 'verdict': '', 'id': '', 'status': '', 'note': ''}
            if not hit:
                row['status'] = 'not picked up'; n['left out'] += 1
            elif len(ids) > 1:
                row['status'] = 'conflict: several IDs'; n['left out'] += 1
            else:
                v, note = verdict(ids[0], ix)
                if v is None:
                    row.update(status='left out', note=note); n['left out'] += 1
                else:
                    res.append(dict(v, mention=m['id'])); used.update(hit); n['matched'] += 1
                    row.update(verdict=v['verdict'], id=v.get('id') or v.get('registry_id', ''), status='matched', note=note)
            rows.append(row)
        for p in prs:
            if p not in used and p[1]:
                rows.append({'record': rid, 'mention': '', 'words': '', 'record_words': p[0], 'record_id': p[1],
                             'status': 'in the record, no mention of the input', 'note': p[2]})
        json.dump({'record': rid, 'results': res}, open(os.path.join(a.out, rid + '.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
    rep = a.report or os.path.join(a.out, 'align_report.tsv')
    cols = ['record', 'mention', 'words', 'record_words', 'record_id', 'how', 'verdict', 'id', 'status', 'note']
    with open(rep, 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, cols, delimiter='\t', restval=''); w.writeheader(); w.writerows(rows)
    print(f"{n['records']} of {len(inputs)} biographies have a record; mentions matched {n['matched']}, left out {n['left out']}; "
          f'report {rep}')


if __name__ == '__main__':
    main()
