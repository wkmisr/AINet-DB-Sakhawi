#!/usr/bin/env python3
"""The sheet on which a colleague reads a few lives before seeing the machine's answer (the measure of the error rate).

  python3 -I tools/pipeline/reader_sheet/build.py BATCH_DIR PACK_NAME TITLE OUT.html AIND-Dxxxxx [AIND-Dxxxxx ...]

Only relations with the subject are compared; sources, relations between two others and the first person's items
stay as they are in the record. The page holds text of the edition: it is private, not for the public repository.
"""
import os, sys, re, json
HERE = os.path.dirname(os.path.abspath(__file__))
for p in ('../../extract', '../../identify', '../../identify/trial', '..'):
    sys.path.insert(0, os.path.join(HERE, p))
from locate import locate_items                       # noqa: E402
from results import load_run, conclusions             # noqa: E402
import aind_names as A                                # noqa: E402
FROM = {'father': 'parent', 'mother': 'parent', 'son': 'child', 'daughter': 'child', 'brother': 'sibling', 'sister': 'sibling', 'grandfather': 'grand',
        'grandmother': 'grand', 'grandson': 'grand', 'paternal_uncle': 'uncle', 'maternal_uncle': 'uncle', 'siblings_child': 'kin', 'cousin': 'kin', 'relative': 'kin',
        'father-in-law': 'inlaw', 'brother-in-law': 'inlaw'}
BACK = {'teacher': 'student', 'parent': 'child', 'child': 'parent', 'patron': 'client', 'predecessor': 'successor', 'deputy': 'deputyof', 'uncle': 'kin', 'mediator': 'other'}
NARRATOR = 'AIND-D07578'


def main(a):
    batch, pack, title, out, ids = a[0], a[1], a[2], a[3], a[4:]
    ix = A.Index(); lives, entries = [], {}
    run = load_run(os.path.join(batch, 'identify', 'runs', 'HL_S'))
    for rid in ids:
        text = json.load(open(os.path.join(batch, 'inputs', rid + '.json'), encoding='utf-8'))['text']
        ans = json.load(open(os.path.join(batch, 'extract', 'O', rid + '.json'), encoding='utf-8'))['answer']
        items = ans['items']; spans, _ = locate_items(text, items); at = {i['n']: s for i, s in zip(items, spans)}; it = {i['n']: i for i in items}
        con = conclusions(run.get(rid)); rels = []
        for r in ans.get('relations') or []:
            if r['type'] == 'source' or 0 not in (r['a'], r['b']):
                continue
            n = r['a'] or r['b']; t = FROM.get(r['type'], r['type']); t = t if r['a'] else BACK.get(t, t)
            if not at.get(n):
                continue
            c = con.get(f'm{n}'); pid = NARRATOR if it[n].get('who') == 'narrator' else (c or {}).get('id')
            rels.append({'s': list(at[n]), 't': t, 'id': pid, 'v': (c or {}).get('verdict'), 'n': int(it[n].get('who') == 'narrator')})
            if pid and it[n].get('who') != 'narrator' and pid not in entries and pid in ix.pos:
                e = re.sub(r'\s+', ' ', ix.read(pid)).strip(); e = re.sub(r'^\$+\s*(\d+\s)?', '', e)
                d = [m.start() for m in re.finditer(r'(?<![\u0621-\u064A])و?مات(?![\u0621-\u064A])', e)]
                entries[pid] = {'head': e[:150] + (' …' if len(e) > 150 else ''), 'died': '… ' + e[d[-1]:d[-1] + 90] + ' …' if d else '', 'text': e[:2500]}
        lives.append({'id': rid, 'text': text, 'rels': rels})
    data = json.dumps({'pack': pack, 'lives': lives, 'entries': entries}, ensure_ascii=False).replace('<', '\\u003c')
    page = open(os.path.join(HERE, 'template.html'), encoding='utf-8').read().replace('__TITLE__', title).replace('__DATA__', data)
    open(out, 'w', encoding='utf-8').write(page)
    print(len(lives), 'lives,', sum(len(x['rels']) for x in lives), 'relations,', len(page), 'characters')


if __name__ == '__main__':
    main(sys.argv[1:])
