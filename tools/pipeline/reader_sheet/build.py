#!/usr/bin/env python3
"""The sheet on which a colleague reads a few lives before seeing the machine's answer (the measure of the error rate).

  python3 -I tools/pipeline/reader_sheet/build.py BATCH_DIR PACK_NAME TITLE OUT.html AIND-Dxxxxx [AIND-Dxxxxx ...]

--records OUT_DIR: compare with the finished records (assemble.py) and not with the first reader's answer.
Only relations with the subject are compared; sources, relations between two others and the first person's items
stay as they are in the record. The page holds text of the edition: it is private, not for the public repository.
"""
import os, sys, re, csv, json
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
# the subject's own name is marked beforehand and cannot be picked. By rule, not from the machine's answer: up to the first word of
# kin or service («سبط», «أخو», «ربيب» …) or the end of the heading, so that people named in the heading can still be picked
STOP = re.compile(r'(?<![\u0621-\u064A])(?:[وف]?(?:سبط|أخو|أخي|أخ|شقيق|والد|والدة|حفيد|ربيب|صهر|ختن|عتيق|مولى|زوج|زوجة|نقيب|تلميذ|خادم|صاحب|دوادار|خال|عم|قريب|أبوه|أبوها|جده|أمه|أحد|ممن|ولد|ولدت|مات|ماتت|قال|ذكره|ذكرها|سمع|سمعت|قدم|كان|كانت|وكانا|هلك|أخذ|تفقه|تخرج|أصله|أصلها|ولي|ناب|ترقى|تأمر|اشتغل|لازم|حفظ|نشأ|نشأت|تلا|قرأ|أجاز|حضر|عرض|انتقل|استقر|رأيته|لقيني|لقيته|شيخنا|تزوج|تزوجها|باشر|تكسب|حج|جاور|خدم|رقاه|عمل|صار|اتصل|سافر|طلب|برع|درس|أفتى|صحب|اختص|بيض)|ابنة? (?:أخي|أخت|عم|خال|بنت)|(?:الماضي|الآتي|المذكور)[ةه]?)(?![\u0621-\u064A])')


csv.field_size_limit(10 ** 8)
REG = {r['id']: r['name_ar'] for r in csv.DictReader(open(os.path.join(HERE, '..', '..', '..', 'authority', 'persons_registry.tsv'), encoding='utf-8'), delimiter='\t') if r['id'].startswith('TMP')}


def own_name(text, persons=()):
    m0 = re.match(r'\$*\s*(?:\d+\s)?', text); end = len(text)
    dot = re.search(r'\s?[.،,:]', text[m0.end():])
    if dot:
        end = m0.end() + dot.start()
    k = STOP.search(text, m0.end() + 1, end)
    end = k.start() if k else end
    # never over a person that either reader picked there («الأشرفي برسباي»), or the colleague could not pick him
    end = min([end] + [a for a, b in persons if m0.end() < a < end])
    return [m0.end(), end]


def of_records(out, rid, text):
    """The people and the relations with the subject as they stand in the finished record (after the judge and the review)."""
    import yaml
    y = yaml.safe_load(open(os.path.join(out, 'meta', rid + '.yml'), encoding='utf-8'))
    body = open(os.path.join(out, 'text', rid + '.md'), encoding='utf-8').read().split('\n', 1)[1].rstrip('\n')
    M = {m['id']: m for m in y.get('mentions') or []}; status = {p['id']: p['status'] for p in y.get('persons') or []}; at, done = {}, 0
    tag = re.compile(r'@[A-Z]\d+\[(m\d+)\] ')
    for m in tag.finditer(body):                       # where the tagged word begins once the tags are out
        w = body[:m.start()]; w0 = len(tag.sub('', w)); q = M[m[1]]['quote']; a = text.find(q, w0)
        if 0 <= a < w0 + 12:
            at[m[1]] = [a, a + len(q)]
    rels = []
    for r in y.get('relations') or []:
        n = r['active'] if r['passive'] == rid else r['passive'] if r['active'] == rid else None
        if n not in at or r.get('polarity') == 'negative':
            continue
        t = FROM.get(r['subtype'], r['subtype']); t = t if r['passive'] == rid else BACK.get(t, t); ref = M[n].get('ref') or ''
        rels.append({'s': at[n], 't': t, 'id': ref if '#' not in ref and ref else None, 'v': 'identified' if ref and '#' not in ref else status.get(ref.split('#')[-1]),
                     'n': int(ref == NARRATOR)})
    return [tuple(at[k]) for k, m in M.items() if m['kind'] == 'person' and k in at], rels


def main(a):
    records = a.pop(a.index('--records') + 1) if '--records' in a else None
    a = [x for x in a if x != '--records']
    batch, pack, title, out, ids = a[0], a[1], a[2], a[3], a[4:]
    ix = A.Index(); lives, entries = [], {}
    run = load_run(os.path.join(batch, 'identify', 'runs', 'HL_S'))
    for rid in ids:
        text = json.load(open(os.path.join(batch, 'inputs', rid + '.json'), encoding='utf-8'))['text']
        ans = json.load(open(os.path.join(batch, 'extract', 'O', rid + '.json'), encoding='utf-8'))['answer']
        items = ans['items']; spans, _ = locate_items(text, items); at = {i['n']: s for i, s in zip(items, spans)}; it = {i['n']: i for i in items}
        who = [at[i['n']] for i in items if i['kind'] == 'person' and at.get(i['n'])]
        k = os.path.join(batch, 'extract', 'K', rid + '.json')
        ki = [i for i in ((json.load(open(k, encoding='utf-8')).get('answer') or {}).get('items') or []) if i.get('kind') == 'person'] if os.path.exists(k) else []
        who += [x for x in locate_items(text, ki)[0] if x]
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
        if records:
            mine, rels = of_records(records, rid, text); who += mine
            for r in rels:
                if r['id'] and not r['n'] and r['id'] not in entries and r['id'] in ix.pos:
                    e = re.sub(r'^\$+\s*(\d+\s)?', '', re.sub(r'\s+', ' ', ix.read(r['id'])).strip())
                    d = [m.start() for m in re.finditer(r'(?<![\u0621-\u064A])و?مات(?![\u0621-\u064A])', e)]
                    entries[r['id']] = {'head': e[:150] + (' …' if len(e) > 150 else ''), 'died': '… ' + e[d[-1]:d[-1] + 90] + ' …' if d else '', 'text': e[:2500]}
        for r in rels:                                  # no life of his own, but a row of the registry
            if r['id'] and r['id'] not in entries and r['id'] in REG:
                entries[r['id']] = {'head': REG[r['id']] + '（この本に独立の伝記はない人）', 'died': '', 'text': ''}
        seen = set()
        for r in rels:                                  # one judgement for each person of a life; «شيخنا» alone is fixed by the conventions
            r['skip'] = int(r['id'] in seen or bool(re.fullmatch(r'[وفبل]*شيخنا', text[slice(*r['s'])]))); seen.add(r['id'] or object())
        lives.append({'id': rid, 'text': text, 'own': own_name(text, who), 'rels': rels})
    data = json.dumps({'pack': pack, 'lives': lives, 'entries': entries}, ensure_ascii=False).replace('<', '\\u003c')
    page = open(os.path.join(HERE, 'template.html'), encoding='utf-8').read().replace('__TITLE__', title).replace('__DATA__', data)
    open(out, 'w', encoding='utf-8').write(page)
    print(len(lives), 'lives,', sum(len(x['rels']) for x in lives), 'relations,', len(page), 'characters')


if __name__ == '__main__':
    main(sys.argv[1:])
