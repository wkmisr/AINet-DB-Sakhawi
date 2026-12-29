#!/usr/bin/env python3
"""Persons without a number whose very words are a row of authority/persons_registry.tsv.   registry_candidates.py OUT_DIR ROOT

Prints a line for each, with the passage and the note of the row. Nothing is set: of the 57 of prod_001 three were
namesakes (AIND-D00298 القلانسي, a man of the 7th century; AIND-D00229 ابن القارى and محمد بن العجمي) and four rows are
not one man, so W reads the list and writes the numbers into lists/NAME_review.json."""
import csv, glob, os, re, sys
import yaml
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'identify', 'gold'))
from align_gold import norm   # noqa: E402
csv.field_size_limit(10 ** 8)
key = lambda w: re.sub(r'^[وف](?=ا)', '', norm(re.sub(r' \(.*', '', w)))


def main():
    out, root = sys.argv[1:3]; rows, n = {}, 0
    for r in csv.DictReader(open(os.path.join(root, 'authority', 'persons_registry.tsv'), encoding='utf-8'), delimiter='\t'):
        if r['status'] == 'active' and not r['id'].startswith('AIND-'):
            for w in [r['name_ar']] + re.split(r'\s*[|;؛]\s*', r['aliases'] or ''):
                if len(key(w).split()) > 1 or key(w).startswith(('ال', 'ابن')):      # not a bare «أحمد»
                    rows.setdefault(key(w), {})[r['id']] = r
    for f in sorted(glob.glob(os.path.join(out, 'meta', '*.yml'))):
        y = yaml.load(open(f, encoding='utf-8'), Loader=yaml.CSafeLoader)
        t = open(f.replace('/meta/', '/text/').replace('.yml', '.md'), encoding='utf-8').read()
        for m in y.get('mentions') or []:
            got = rows.get(key(m['quote'])) if m['kind'] == 'person' and '#' in m.get('ref', '') else None
            if got:
                a, b = t.split(f"[{m['id']}] ", 1); clean = lambda s: re.sub(r'\s+', ' ', re.sub(r'@[A-Z]\d+\[m\d+\] ?|@[A-Z]\d+$', '', s))
                print(f"{y['id']}.{m['id']} …{clean(a)[-90:]}⟦{clean(b)[:70]}"); n += 1
                for k, r in got.items():
                    print('     ', k, r['name_ar'], '|', (r['note'] or '')[:160])
    print(n, 'to read')


if __name__ == '__main__':
    main()
