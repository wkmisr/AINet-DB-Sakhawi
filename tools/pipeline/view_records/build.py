"""Read-only page of the lives made by the new method: text with its marks, persons, relations, the rest.

  build.py DATA_V01 CORPUS OUT_DIR      (then publish OUT_DIR as a private artifact)
Writes records.json (one life per line), names.json (the numbers used, with the name and the head of the entry) and index.html.
"""
import csv, glob, json, os, re, shutil, sys
import yaml

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..', '..', '..')
data, corpus, out = sys.argv[1:4]; os.makedirs(out, exist_ok=True)
Loader = getattr(yaml, 'CSafeLoader', yaml.SafeLoader)
heads = {m[1]: re.sub(r'\s+', ' ', re.sub(r'^[^#]*#\$?', '', m[2], count=1)).strip() for m in
         re.finditer(r'^###\$+(AIND-\w+) (.*?)(?=^###|\Z)', open(corpus, encoding='utf-8').read(), re.S | re.M)}
reg = {}
for f, col in (('persons', 'name_ar'), ('entities', 'label_ar')):
    for r in csv.DictReader(open(os.path.join(ROOT, 'authority', f + '_registry.tsv'), encoding='utf-8'), delimiter='\t'):
        reg[r['id']] = (r[col], r.get('label_latn') or '')
for r in csv.reader(open(os.path.join(ROOT, 'docs', 'authority', 'gn_entities.tsv'), encoding='utf-8'), delimiter='\t'):
    if len(r) > 4:
        reg['gn:' + r[0]] = (r[3].split(' | ')[0] or r[2], r[4])
lists = {}
for n in ('prod_001', 'prod_002'):
    for x in open(os.path.join(HERE, '..', 'lists', n + '.txt'), encoding='utf-8'):
        if x.startswith('AIND'):
            lists[x.split()[0]] = n
used, recs = set(), []


def words(md):
    """[word …], {mention: [first, last]}: a tag «@P12[m3]» covers the next 2 words and leaves out 1 letter in front"""
    ws, spans, wait = [], {}, []
    for tok in md.replace('\n', ' \n ').split(' '):
        m = re.fullmatch(r'@([A-Z])(\d)(\d+)\[(m\d+)\]', tok)
        if m:
            wait.append((m[4], int(m[2]), int(m[3])))
        elif tok:
            for i, pre, n in wait:
                spans[i] = [len(ws), len(ws) + n - 1, pre]
            wait = []; ws.append(tok)
    return ws, spans


for f in sorted(glob.glob(os.path.join(data, 'meta', '*.yml'))):
    s = open(f, encoding='utf-8').read()
    if 'tools/pipeline/assemble.py' not in s:
        continue
    d = yaml.load(s, Loader=Loader); rid = d['id']
    md = open(os.path.join(data, 'text', os.path.basename(f)[:-4] + '.md'), encoding='utf-8').read().split('\n', 1)[1].strip()
    ws, spans = words(md)
    left = set(spans) ^ {m['id'] for m in d.get('mentions') or []}
    if left or any(b >= len(ws) for _, b, _ in spans.values()):
        print('CHECK', rid, sorted(left))
    ms = [{k: v for k, v in m.items() if k in ('id', 'kind', 'quote', 'ref', 'cert', 'value', 'speaker')} for m in d.get('mentions') or []]
    for m in ms:
        m['at'] = spans.get(m['id'])
    used |= set(re.findall(r'(?:AIND-D\w+|TMP-\w-\d+|gn:\d+|wd:Q\d+)', json.dumps(d, ensure_ascii=False)))
    recs.append({'id': rid, 'set': lists.get(rid, 'trial'), 'ref': bool(d.get('entry')), 'name': d['name']['full'], 'w': ws, 'm': ms, 'tr': d.get('translation'),
                 'long': len(md), 'low': sum(m['kind'] == 'person' and m.get('cert') in ('low', 'medium') for m in ms),
                 **{k: d[k] for k in ('birth', 'death', 'persons', 'relations', 'states', 'events', 'sources', 'notes') if d.get(k)}})
used -= {None}
names = {i: [reg.get(i, ('', ''))[0] or heads.get(i, '')[:60], reg.get(i, ('', ''))[1], heads.get(i, '')[:420]] for i in sorted(used)}
for n, x in (('records.json', recs), ('names.json', [[k, *v] for k, v in names.items()])):
    with open(os.path.join(out, n), 'w', encoding='utf-8') as g:
        g.write('[\n' + ',\n'.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) for r in x) + '\n]\n')
shutil.copy(os.path.join(HERE, 'index.html'), out)
print(len(recs), 'lives;', len(names), 'numbers; no name for', [k for k, v in names.items() if not v[0]][:10])
