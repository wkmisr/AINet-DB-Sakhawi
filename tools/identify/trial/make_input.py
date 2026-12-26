#!/usr/bin/env python3
"""Build the input of one identification run (guideline sec. 1; prompts/identify.user.template.md).

  make_input.py from-gold FORM.xlsx OUTDIR            one JSON per biography sheet of the gold form
  make_input.py from-mentions MENTIONS.json OUTDIR    {"record": "AIND-D…", "mentions": [{"id","quote","role","speaker"}]}
  make_input.py show INPUT.json                       print the user message built from an input file

A gold sheet: row 1 = ID, row 2 = text, row 3 = column heads, then one item per row
(行, 種類, 本文の語句, 関係・出来事の種類, 相手, 年・地名など, 肯定／否定, 備考). Rows whose 種類 is 人物 become mentions m<行>.
"""
import os, sys, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from toolbox import Toolbox
import aind_names

PARTS = [(10605, 'men by name'), (11135, 'men by kunya'), (11399, 'laqabs and by-names'), (12130, 'nisbas'),
         (12843, '«ابن X» names and unnamed men'), (13664, 'women by name'), (13851, 'women by kunya'), (99999, 'unnamed women')]
KIN = {'父': 'father', '母': 'mother', '子': 'son', '息子': 'son', '娘': 'daughter', '兄弟': 'brother', '兄': 'brother', '弟': 'brother',
       '姉妹': 'sister', '祖父': 'grandfather', '孫': 'grandson', 'おじ': 'paternal_uncle', '叔父': 'paternal_uncle', '伯父': 'paternal_uncle',
       'いとこ': 'cousin', '甥': 'siblings_child', '姪': 'siblings_child'}
KIN.update({k: k for k in ('father', 'mother', 'son', 'daughter', 'brother', 'sister', 'grandfather', 'grandson',
                           'paternal_uncle', 'cousin', 'siblings_child', 'ancestor', 'descendant')})
PRE_K = 20


def part_of(rid):
    n = int(rid[6:11])
    return next(name for top, name in PARTS if n <= top)


def kin_of(role):
    for word in re.split(r'[／/、,（）() ]+', role or ''):
        if word in KIN:
            return KIN[word]
    return None


def mark(text, mentions):
    """Insert ⟦mN⟧…⟦/mN⟧ round each mention's words. `occurrence` (1-based) picks among repeats; without it the
    first occurrence not yet used is taken. A mention wholly inside another (a kin word inside a longer phrase,
    e.g. the brother in «son of his brother») is marked nested; partial overlaps are refused.
    Returns (marked text, ids not found)."""
    spans, used, missing = [], [], []
    for m in mentions:
        q = m['quote'].strip()
        starts = [x.start() for x in re.finditer(re.escape(q), text)]
        if m.get('occurrence'):
            starts = starts[m['occurrence'] - 1:m['occurrence']]
        ok = lambda s, n: all(s + n <= b or s >= e or (b <= s and s + n <= e and (b, e) != (s, s + n))
                              or (s <= b and e <= s + n and (b, e) != (s, s + n)) for b, e in used)
        free = [s for s in starts if ok(s, len(q))]
        if not q or not free:
            missing.append(m['id']); continue
        used.append((free[0], free[0] + len(q))); spans.append((free[0], free[0] + len(q), m['id']))
    tags = [(b, 1, -(e - b), f'⟦{mid}⟧') for b, e, mid in spans] + [(e, 0, e - b, f'⟦/{mid}⟧') for b, e, mid in spans]
    out, last = [], 0
    for pos, _, _, tag in sorted(tags):            # at one position: closes first, then the longer span opens first
        out += [text[last:pos], tag]; last = pos
    out.append(text[last:])
    return ''.join(out), missing


def build(tb, record, mentions, text=None):
    ix = tb.ix
    text = re.sub(r'\s+', ' ', text or ix.read(record)).strip()
    marked, missing = mark(text, mentions)
    i = ix.pos[record]
    nb = lambda j: tb.head(ix.persons[j]['id']) if 0 <= j < len(ix.persons) else None
    pre = {}
    for m in mentions:
        o = ix.out_of_scope_match(m['quote'])                       # the whole mention is a form of the list
        if o:
            m['out_of_scope_list'] = f"{o['id']} {o['name_ar']} ({aind_names.oos_label(o)})"
        res, _ = ix.presearch(record, m['quote'], kind=kin_of(m.get('role')), k=PRE_K)
        pre[m['id']] = [dict(tb.head(p), score=s, why=w) for p, s, w in res if s > 0]      # no name in the words: no list
    rev = ix.reverse(record)
    return {'record': record, 'part': part_of(record), 'heading': ix.persons[i]['name'],
            'before': nb(i - 1), 'after': nb(i + 1), 'text': marked, 'mentions': mentions, 'presearch': pre,
            'reverse': [tb.head(p) for p in rev['xml'] if p in ix.pos], 'not_marked': missing}


def user_message(inp):
    """The user message of prompts/identify.user.template.md."""
    L = [f"RECORD: {inp['record']}", f"PART OF THE BOOK: {inp['part']}", f"HEADING: {inp['heading']}"]
    for label, key in (('ENTRY BEFORE', 'before'), ('ENTRY AFTER', 'after')):
        h = inp.get(key)
        L.append(f"{label}: {h['id']} {h['heading']}" if h else f'{label}: (none)')
    L += ['', 'TEXT (mentions are marked ⟦mN⟧ … ⟦/mN⟧; nothing else in the text has been changed):', inp['text'], '', 'MENTIONS:']
    for m in inp['mentions']:
        s = f"- {m['id']} | words: «{m['quote']}» | part in the text: {m.get('role') or '—'} | speaker: {m.get('speaker') or 'narrator'}"
        if m.get('out_of_scope_list'):
            s += f" | on the out-of-scope list: {m['out_of_scope_list']}"
        L.append(s)
    L += ['', 'PRE-SEARCH (name search, nasab shift and neighbours, run by script; `why` shows what matched):']
    for m in inp['mentions']:
        L.append(f"{m['id']}:")
        cands = inp['presearch'].get(m['id']) or []
        for n, c in enumerate(cands, 1):
            st = f" | {c['status']} → {c.get('target', '?')}" if c.get('status') else ''
            L.append(f"  {n}. {c['id']} | {c['heading'][:160]}{st} | score {c['score']} | {' '.join(c['why'])}")
        if not cands:
            L.append('  (no candidates)')
    L += ['', 'ENTRIES THAT REFER TO THE SUBJECT OF THIS BIOGRAPHY (from reviewed records; may be incomplete):']
    L += [f"- {h['id']} | {h['heading'][:160]}" for h in inp['reverse']] or ['(none)']
    L += ['', 'Identify every mention and return the JSON object described in your instructions.']
    return '\n'.join(L)


def gold_sheets(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True)
    for ws in wb.worksheets:
        rid = ws.cell(1, 2).value
        if not (isinstance(rid, str) and rid.startswith('AIND-D')):
            continue
        text = re.sub(r'^\d+\s+', '', str(ws.cell(2, 1).value or '').strip())      # running number of the print
        ms = []
        for row in ws.iter_rows(min_row=4, values_only=True):
            no, kind, quote, role, other, _, polarity, memo = (list(row) + [None] * 8)[:8]
            if (kind or '').strip() != '人物' or not quote:
                continue
            m = {'id': f'm{no}', 'quote': str(quote).strip(), 'role': (role or '').strip()}
            if other:
                m['role'] += f' (with row {other})'
            if polarity and '否定' in str(polarity):
                m['role'] += ' (denied by the author)'
            if memo:
                m['memo'] = str(memo).strip()
            ms.append(m)
        yield rid, text, ms


def main(a):
    if len(a) < 2 or a[0] not in ('from-gold', 'from-mentions', 'show'):
        sys.exit(__doc__)
    if a[0] == 'show':
        print(user_message(json.load(open(a[1], encoding='utf-8')))); return
    tb = Toolbox(); os.makedirs(a[2], exist_ok=True)
    items = gold_sheets(a[1]) if a[0] == 'from-gold' else \
        [(d['record'], d.get('text'), d['mentions']) for d in [json.load(open(a[1], encoding='utf-8'))]]
    for rid, text, ms in items:
        inp = build(tb, rid, ms, text)
        json.dump(inp, open(os.path.join(a[2], rid + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(rid, len(ms), 'mentions', ('NOT MARKED: ' + ' '.join(inp['not_marked'])) if inp['not_marked'] else '')


if __name__ == '__main__':
    main(sys.argv[1:])
