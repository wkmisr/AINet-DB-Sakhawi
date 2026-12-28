#!/usr/bin/env python3
"""One page per life: everything a person has to decide about a biography on one screen.
usage: build.py BATCH_DIR OUT_DIR CORPUS AUTHORITY_DIR TRANSLATIONS PAGE.html --batch NAME [--rows rows.json]
         [--person-proposals p.json] [--relation-proposals r.json] [--sample 60]
BATCH_DIR: results of run_all.sh; OUT_DIR: records assemble.py built from them; rows.json: verify_relations.py merge."""
import argparse, csv, glob, hashlib, json, os, re
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
TAG = re.compile(r'@[A-Z](\d)\d+\[(m\d+)\] ')     # the first digit: letters before the name («و», «لل») that the tag does not cover
ap = argparse.ArgumentParser()
for x in ('batch_dir', 'out_dir', 'corpus', 'authority', 'translations', 'page'):
    ap.add_argument(x)
ap.add_argument('--batch', required=True); ap.add_argument('--rows'); ap.add_argument('--person-proposals')
ap.add_argument('--relation-proposals'); ap.add_argument('--date-notes'); ap.add_argument('--sample', type=int, default=60)
a = ap.parse_args()
load = lambda p: json.load(open(p, encoding='utf-8')) if p else {}
C = open(a.corpus, encoding='utf-8').read()
T = {m[1]: re.sub(r'\s+', ' ', re.sub(r'^\| \d+\$# ?\$* ?', '', m[2])).strip()
     for m in re.finditer(r'^###\$+(AIND-\w+) (.*?)(?=^###|\Z)', C, re.S | re.M)}
PER = {r['id']: r for r in csv.DictReader(open(os.path.join(a.authority, 'persons_registry.tsv'), encoding='utf-8'), delimiter='\t')}
ENT = {r['id']: r for r in csv.DictReader(open(os.path.join(a.authority, 'entities_registry.tsv'), encoding='utf-8'), delimiter='\t')}
TR, PP, RP = load(a.translations), load(a.person_proposals), load(a.relation_proposals)
DN = load(a.date_notes)
rows = load(a.rows).get('rows', []) if a.rows else []
R = {r['key']: r for r in rows}
AG = {(r['record'], r['mention']): r for r in csv.DictReader(open(os.path.join(a.batch_dir, 'identify/verify/HL_S/agreement.tsv'), encoding='utf-8'), delimiter='\t')}
h = lambda k: int(hashlib.sha256(k.encode()).hexdigest(), 16)


def clip(t, rx):
    m = re.findall(rx, t)
    return m[-1].strip() if m else ''


entries = {}
def entry(i):
    if i in entries or not i:
        return
    if i in T:
        t = T[i]
        entries[i] = {'head': ' '.join(re.sub(r'^\d+ ', '', t).split()[:28]), 'born': (re.findall(r'(?:ولد|مولده)\b[^.،]{0,70}', t) or [''])[0].strip(),
                      'died': clip(t, r'(?:مات|ومات|توفي|ماتت|قتل)\b[^.،]{0,70}'), 'text': t[:1800] + (' …' if len(t) > 1800 else '')}
    elif i in PER:
        entries[i] = {'head': PER[i]['name_ar'], 'born': '', 'died': '', 'text': '', 'reg': PER[i]['note'][:300]}


lives, agreed = [], []
for f in sorted(glob.glob(os.path.join(a.out_dir, 'meta', '*.yml'))):
    rec = yaml.safe_load(open(f, encoding='utf-8')); rid = rec['id']
    body = open(os.path.join(a.out_dir, 'text', rid + '.md'), encoding='utf-8').read().split('\n')[1]
    plain, pos, skip, last = '', {}, {}, 0
    for t in TAG.finditer(body):
        plain += body[last:t.start()]; pos[t.group(2)] = len(plain) + int(t.group(1)); skip[t.group(2)] = int(t.group(1)); last = t.end()
    plain += body[last:]
    ms = {m['id']: m for m in rec['mentions']}
    ans = {r['mention']: r for r in load(os.path.join(a.batch_dir, 'identify/runs/HL_S', rid + '.json'))['answer']['results']}
    pre = load(os.path.join(a.batch_dir, 'identify/inputs', rid + '.json')).get('presearch', {})
    persons = []
    for m in rec['mentions']:
        if m['kind'] != 'person':
            continue
        n, x, ag = m['id'], ans.get(m['id'], {}), AG.get((rid, m['id']), {})
        key = f'{rid}.{n}'; ref = (m.get('ref') or '') if '#' not in (m.get('ref') or '') else ''
        reg = next((v for v in (x.get('same_as'), x.get('registry_id')) if isinstance(v, str) and v.startswith('TMP-P')), None)
        c = {'key': key, 'm': n, 'q': m['quote'], 's': pos[n], 'n': len(m['quote']) - (skip[n] if not plain.startswith(m['quote'], pos[n]) else 0), 'v': x.get('verdict') or ('identified' if ref.startswith('AIND') else 'undetermined'),
             'id': x.get('id') or (ref if ref.startswith('AIND') else None) or reg, 'cert': x.get('certainty') or m.get('cert'),
             'note': x.get('note') or x.get('decides') or '', 'ev': [[e.get('entry'), e.get('quote')] for e in x.get('evidence') or []],
             'chk': [ag.get('verifier') or '', ag.get('verifier_certainty') or '', ag.get('agree') or '']}
        if ref == 'AIND-D07578' and not x:
            c['v'], c['fixed'] = 'narrator', True
        cands = [c['id']] + [k['id'] for k in x.get('candidates') or []] + [k['id'] for k in x.get('rejected') or []] + [k['id'] for k in pre.get(n, [])[:3]]
        q = PP.get(key)
        if q:
            c['prop'] = q; cands.insert(0, q.get('id'))
        c['cands'] = [i for k, i in enumerate(cands) if i and i not in cands[:k] and (i in T or i in PER)][:6]
        c['why'] = {k['id']: k.get('reason') or k.get('against') or '' for k in (x.get('rejected') or []) + (x.get('candidates') or [])}
        for i in c['cands']:
            entry(i)
        c['g'] = 0 if q or c['v'] == 'undetermined' or ag.get('agree') == 'no' or (not ag and not c.get('fixed')) else 2
        persons.append(c)
        if c['g'] == 2 and not c.get('fixed'):
            agreed.append(c)
    rels = []
    for r in (rec.get('relations') or []) + [{'id': s['id'], 'subtype': 'source', 'active': (s.get('persons') or s.get('works'))[0]['mention'],
                                              'passive': s.get('about', rid)} for s in rec.get('sources') or []]:
        key = f"{rid}.{r['id']}"; w = R.get(key, {}); ck = w.get('check', {})
        d = {'key': key, 't': r['subtype'], 'a': r['active'] if r['active'] in ms else 0, 'b': r['passive'] if r['passive'] in ms else 0,
             'how': w.get('how') or r.get('phrase') or '', 'chk': {k: ck.get(k) for k in ('verdict', 'type', 'reason_ja', 'evidence', 'flags') if ck.get(k)},
             'g': 0 if RP.get(key) else w.get('grp', 2)}
        if RP.get(key):
            d['prop'] = RP[key]
        rels.append(d)
    ents = []
    fin = {x['n']: x for x in load(os.path.join(a.batch_dir, 'entities_final', rid + '.json')) if isinstance(x, dict)}
    for m in rec['mentions']:
        if m['kind'] not in ('place', 'institution', 'office', 'work'):
            continue
        x = fin.get(int(m['id'][1:]), {}); e = ENT.get(m.get('ref') or '', {})
        ents.append({'key': f"{rid}.{m['id']}", 'm': m['id'], 'k': m['kind'], 'q': m['quote'], 's': pos[m['id']], 'n': len(m['quote']) - (skip[m['id']] if not plain.startswith(m['quote'], pos[m['id']]) else 0), 'ref': m.get('ref'),
                     'label': e.get('label_ar', ''), 'cls': e.get('class', ''), 'how': 'dic' if x.get('by') == 'dictionary' and not x.get('check') else 'mod',
                     'note': (x.get('note') or '') if x.get('by') != 'dictionary' else (x.get('check') or ''),
                     'pl': (ENT.get(x.get('place') or '') or {}).get('label_ar', '')})
    def when(d):
        if not d:
            return ''
        y, *md = str(d.get('ah', '')).split('-')
        o = (y + '年' if y else f"{d.get('notBefore', '')}〜{d.get('notAfter', '')}年" if d.get('notBefore') else '') + (f'{int(md[0])}月' if md else '') + (f'{int(md[1])}日' if len(md) > 1 else '')
        o += {'sun': '（日）', 'mon': '（月）', 'tue': '（火）', 'wed': '（水）', 'thu': '（木）', 'fri': '（金）', 'sat': '（土）'}.get(d.get('weekday'), '')
        return o + ('ごろ（確度 ' + d['cert'] + '）' if d.get('cert') else '')
    dates, used = [], set()
    for k, name in (('birth', '生'), ('death', '没')):
        x = rec.get(k)
        if x:
            q = [i for i in ((x.get('date') or {}).get('month_mention'), x.get('mention')) if i in ms]; used.update(q)
            dates.append({'key': f'{rid}.{k[0]}', 'k': name, 'q': [ms[i]['quote'] for i in q], 'm': q, 'v': when(x.get('date')) or '日付なし',
                          'pl': [[{'burial': '埋葬', 'funeral': '葬儀'}.get(z.get('role'), '場所'), ms[z['mention']]['quote']] for z in x.get('places') or [] if z.get('mention') in ms],
                          'note': DN.get(f'{rid}.{k[0]}', '')})
    for m in rec['mentions']:
        if m['kind'] in ('year', 'month', 'age') and m['id'] not in used:
            v = m.get('value') or {}
            dates.append({'key': f"{rid}.{m['id']}", 'k': {'year': '年', 'month': '月日', 'age': '年齢・期間'}[m['kind']], 'q': [m['quote']], 'm': [m['id']], 'pl': [],
                          'v': f"{v['years']}歳" if 'years' in v else when(v) or (f"{v['m']}月" + (f"{v['d']}日" if v.get('d') else '') if v.get('m') else '値なし'), 'note': DN.get(f"{rid}.{m['id']}", '')})
    marks = [{'m': m['id'], 's': pos[m['id']], 'n': len(m['quote'])} for m in rec['mentions'] if m['kind'] in ('year', 'month', 'age')]
    lives.append({'dates': dates, 'ym': marks, 'id': rid, 'text': plain, 'ja': TR.get(rid, ''), 'persons': persons, 'rels': rels, 'ents': ents})
for c in sorted(agreed, key=lambda c: h(c['key']))[:a.sample]:
    c['g'] = 1
lives.sort(key=lambda l: len(l['text']))
data = {'batch': a.batch, 'checked': bool(rows), 'lives': lives, 'entries': entries}
s = open(os.path.join(HERE, 'index.html'), encoding='utf-8').read()
assert s.count('/*DATA*/') == 1
s = s.replace('/*DATA*/', 'const DATA=' + json.dumps(data, ensure_ascii=False).replace('<', '\\u003c') + ';')
open(a.page, 'w', encoding='utf-8').write(s)
import collections
print(len(lives), 'lives; persons', dict(collections.Counter(p['g'] for l in lives for p in l['persons'])), 'relations', dict(collections.Counter(r['g'] for l in lives for r in l['rels'])),
      'other', sum(len(l['ents']) for l in lives), 'entries', len(entries), 'bytes', len(s.encode()))
