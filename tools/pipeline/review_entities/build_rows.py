"""Rows for the office/place review page: every item of entities_final that a model decided.
usage: build_rows.py RESULT_DIR REGISTRY_TSV OUT_JSON"""
import json, glob, os, sys, csv
res, reg, out = sys.argv[1:4]
R = {}
for r in csv.DictReader(open(reg, encoding='utf-8'), delimiter='\t'):
    if r['status'] != 'active':
        continue
    R[r['id']] = {'ar': r['label_ar'], 'la': r['label_latn'], 'cat': r['category'], 'var': r['variants']}
rows = []
for f in sorted(glob.glob(os.path.join(res, 'entities_final', '*.json'))):
    rid = os.path.basename(f)[:-5]
    text = json.load(open(os.path.join(res, 'inputs', rid + '.json'), encoding='utf-8'))['text']
    for it in json.load(open(f, encoding='utf-8')):
        chk = it.get('check') or ''
        if not chk.startswith('decided by a model'):
            continue
        q = it['quote']; p = text.find(q)
        rows.append({
            'key': f"{rid}.n{it['n']}", 'rid': rid, 'n': it['n'], 'kind': it['kind'], 'quote': q,
            'verdict': it['verdict'], 'ref': it.get('ref'), 'place': it.get('place'),
            'cert': it.get('certainty'), 'note': it.get('note', ''), 'extra': chk.partition('; ')[2],
            'head': ' '.join(text.split()[:7]),
            'pre': text[max(0, p - 48):p] if p >= 0 else '', 'post': text[p + len(q):p + len(q) + 40] if p >= 0 else '',
        })
order = {'not_an_entity': 0, 'id': 1, 'not_in_table': 3}
def sec(r):
    if r['verdict'] == 'id':
        return 1 if r['cert'] == 'high' else 2
    return order[r['verdict']]
for r in rows:
    r['sec'] = sec(r)
rows.sort(key=lambda r: (r['sec'], r['kind'], r['quote'], r['rid']))
used = {x for r in rows for x in (r['ref'], r['place']) if x}
cats = {'Location', 'Institution', 'Office', 'Text'}
json.dump({'rows': rows, 'reg': {k: v for k, v in R.items() if v['cat'] in cats or k in used},
           'meta': {'batch': 'first100_B174', 'model': 'claude-sonnet-5-5', 'registry': 'main 8a8ca42a'}},
          open(out, 'w', encoding='utf-8'), ensure_ascii=False)
import collections
print(len(rows), collections.Counter(r['sec'] for r in rows), 'missing ctx', sum(1 for r in rows if not r['pre'] and not r['post']), 'reg', len(R))
