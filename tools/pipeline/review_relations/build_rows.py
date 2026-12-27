"""Rows for the relation review page, from records written by assemble.py.
usage: build_rows.py OUT_DIR persons_registry.tsv rows.json [BATCH_NAME]"""
import csv, glob, json, os, re, sys
import yaml
out_dir, reg, out = sys.argv[1:4]
TAG = re.compile(r'@[A-Z](\d)\d+\[(m\d+)\] ')     # the first digit: letters before the name («و», «لل») that the tag does not cover
NAME = {r['id']: r['name_ar'] for r in csv.DictReader(open(reg, encoding='utf-8'), delimiter='\t')}
ENT = {r['id']: r for r in csv.DictReader(open(os.path.join(os.path.dirname(reg), 'entities_registry.tsv'), encoding='utf-8'), delimiter='\t')}


def how(r):
    m = (r.get('methods') or [''])[0]
    m = m.get('label', '') if isinstance(m, dict) else m
    return ENT[m]['label_ar'] if m in ENT else m or r.get('phrase') or ''


SEC = {'kin': 0, 'scholarly': 1, 'social': 2}
rows = []
for f in sorted(glob.glob(os.path.join(out_dir, 'meta', '*.yml'))):
    rec = yaml.safe_load(open(f, encoding='utf-8'))
    rid = rec['id']
    if not rec.get('mentions'):
        continue
    body = open(os.path.join(out_dir, 'text', rid + '.md'), encoding='utf-8').read().split('\n')[1]
    plain, pos, last = '', {}, 0
    for t in TAG.finditer(body):
        plain += body[last:t.start()]; pos[t.group(2)] = len(plain) + int(t.group(1)); last = t.end()
    plain += body[last:]
    ms = {m['id']: m for m in rec['mentions']}
    local = {f"{rid}#{p['id']}": p for p in rec.get('persons') or []}
    head = ' '.join(rec['name']['full'].split()[:6])
    def side(x):
        if x == rid:
            return {'subject': True, 'label': head}
        m = ms[x]; r = m.get('ref') or ''
        d = {'mention': x, 'quote': m['quote'], 'kind': m['kind']}
        if r in local:
            d['status'] = local[r]['status']
        elif r:
            d['ref'] = r; d['name'] = ' '.join((NAME.get(r) or '').split()[:7])
            if m.get('cert'):
                d['cert'] = m['cert']
        return d
    def ctx(mids):
        ps = [(pos[x], pos[x] + len(ms[x]['quote'])) for x in mids if x in pos]
        if not ps:
            return {'pre': '', 'mid': '', 'post': ''}
        s, e = min(p[0] for p in ps), max(p[1] for p in ps)
        marks = sorted(ps)
        return {'from': max(0, s - 75), 'text': plain[max(0, s - 75):e + 30], 'marks': [[a - max(0, s - 75), b - max(0, s - 75)] for a, b in marks]}
    for r in rec.get('relations') or []:
        mids = [x for x in (r['active'], r['passive']) if x != rid]
        rows.append({'key': f"{rid}.{r['id']}", 'rid': rid, 'sec': SEC[r['type']], 'type': r['subtype'],
                     'a': side(r['active']), 'b': side(r['passive']),
                     'how': how(r), 'neg': r.get('polarity') == 'negative',
                     'unsure': r.get('cert') == 'low', 'ctx': ctx(mids)})
    for s in rec.get('sources') or []:
        who = (s.get('persons') or s.get('works'))[0]['mention']
        rows.append({'key': f"{rid}.{s['id']}", 'rid': rid, 'sec': 3, 'type': 'source', 'a': side(who),
                     'b': side(s.get('about', rid)), 'how': '', 'neg': False, 'unsure': False, 'ctx': ctx([who])})
rows.sort(key=lambda r: (r['sec'], r['rid'], int(r['key'].split('.')[1][1:])))
json.dump({'rows': rows, 'meta': {'batch': sys.argv[4] if len(sys.argv) > 4 else ''}}, open(out, 'w', encoding='utf-8'), ensure_ascii=False)
import collections
print(len(rows), collections.Counter(r['sec'] for r in rows), collections.Counter(r['type'] for r in rows))
