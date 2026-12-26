#!/usr/bin/env python3
"""mentions.json から WK の裁定・同定用の xlsx を作る（1〜8件目）。本文は標準出力に出さない。"""
import json, sys, collections, itertools
import openpyxl
from openpyxl.styles import PatternFill, Alignment, Font
from openpyxl.worksheet.datavalidation import DataValidation

M = json.load(open(sys.argv[1], encoding='utf-8'))
src = openpyxl.load_workbook(sys.argv[2], data_only=True)      # 本文を取るため（様式の一つ）
OUT = sys.argv[3]
SHEETS = ['01_D05781', '02_D10588', '03_D13736', '04_D01906', '05_D02041', '06_D09429', '07_D13694', '08_D00974']
NAME = {'wk': 'WK', 'ota': '付け手a', 'ito': '付け手b'}
YEL = PatternFill('solid', fgColor='FFF2CC'); GRN = PatternFill('solid', fgColor='E2EFDA'); RED = PatternFill('solid', fgColor='FCE4D6')
WRAP = Alignment(wrap_text=True, vertical='top')

wb = openpyxl.Workbook()
ex = wb.active; ex.title = '説明'
for line in [
    '金の正解：人物の言及の裁定と同定（1〜8件目）　2026-12-14',
    '3人（WK・付け手a・付け手b）が「人物」と記入した行を、本文中の位置で対応づけた（スクリプトによる機械的な対応。AI は本文を解釈していない）。',
    '1行＝1つの言及の候補。記入した人の語句を横に並べた。',
    '「一致」：その伝記を付けた全員が人物として記入した＝全員。一部だけ＝2人／1人。',
    '「境界」：同じ位置を、ある人は一つの句、別の人は二つに分けて写したもの。採るなら、どう区切るかを裁定メモに。',
    '「別の種類で記入（参考）」：人物と記入しなかった人が、同じ位置を出来事・人物評などで記入していた場合の種類。',
    '黄色の欄に記入：',
    '　裁定＝採る／採らない（全員一致の行は「採る」をあらかじめ入れた。変えてよい）',
    '　同定＝AIND-D番号／TMP-P番号／新規／保留／匿名。WK の記入済みの値（名前など）は「WKの既入力」欄に写した。番号に直して同定欄へ。',
    '　裁定メモ＝区切り方、迷った点など。',
    'AI を使わずに記入する（2026-12-14 の手順。12-16 に、モデルの答えを WK が確認する形に改めた）。',
    'シート「集計」に、伝記ごとの数と、付け手どうしの一致（F1）を載せた。',
]:
    ex.append([line])
ex.column_dimensions['A'].width = 120

summ = wb.create_sheet('集計')
summ.append(['シート', 'レコード', '付けた人', '人物 WK', '人物 付け手a', '人物 付け手b', '言及の候補', '全員一致', 'F1 WK-付け手a', 'F1 WK-付け手b', 'F1 付け手a-付け手b'])
tot = collections.Counter()
for sh in SHEETS:
    gs = [g for g in M if g['sheet'] == sh and any(x['kind'] == '人物' and not x.get('context') for x in g['items'])]
    if not gs:
        continue
    ann = gs[0]['annotated']
    P = {w: {i for i, g in enumerate(gs) if any(x['who'] == w and x['kind'] == '人物' and not x.get('context') for x in g['items'])} for w in ann}
    allag = sum(1 for i in range(len(gs)) if all(i in P[w] for w in ann))
    row = [sh, gs[0]['rid'], '・'.join(NAME[w] for w in ann)]
    for w in ('wk', 'ota', 'ito'):
        row.append(sum(1 for g in gs for x in g['items'] if x['who'] == w and x['kind'] == '人物' and not x.get('context')) if w in ann else '')
    row += [len(gs), allag]
    for w1, w2 in (('wk', 'ota'), ('wk', 'ito'), ('ota', 'ito')):
        if w1 in ann and w2 in ann:
            b = len(P[w1] & P[w2]); row.append(round(2 * b / (len(P[w1]) + len(P[w2])), 3) if P[w1] or P[w2] else '')
            tot[(w1, w2, 'both')] += b; tot[(w1, w2, 'sum')] += len(P[w1]) + len(P[w2])
        else:
            row.append('')
    summ.append(row)
summ.append([])
summ.append(['合計（言及ごとに数えた F1）', '', '', '', '', '', '', '',
             *[round(2 * tot[(a, b, 'both')] / tot[(a, b, 'sum')], 3) for a, b in (('wk', 'ota'), ('wk', 'ito'), ('ota', 'ito'))]])
for c in 'ABCDEFGHIJK':
    summ.column_dimensions[c].width = 13

dv_rule = DataValidation(type='list', formula1='"採る,採らない"', allow_blank=True)
for sh in SHEETS:
    gs = [g for g in M if g['sheet'] == sh and any(x['kind'] == '人物' and not x.get('context') for x in g['items'])]
    if not gs:
        continue
    ann = gs[0]['annotated']
    ws = wb.create_sheet(sh)
    s = src[sh]
    hr = next(i for i in range(1, 40) if str(s.cell(i, 2).value or '').strip() == '種類')
    text = ' '.join(str(s.cell(i, 1).value) for i in range(2, hr) if isinstance(s.cell(i, 1).value, str))
    ws.append(['ID', gs[0]['rid'], '付けた人', '・'.join(NAME[w] for w in ann)])
    ws.append([text]); ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=12)
    ws['A2'].alignment = Alignment(wrap_text=True, vertical='top', horizontal='right', readingOrder=2)
    ws.row_dimensions[2].height = min(400, 15 * (len(text) // 110 + 2))
    hdr = ['No', 'WK の語句', '付け手a の語句', '付け手b の語句', '一致', '境界', '別の種類で記入（参考）', '各人の備考', '裁定', '同定', 'WKの既入力', '裁定メモ']
    ws.append(hdr)
    for c in ws[3]:
        c.font = Font(bold=True)
    ws.add_data_validation(dv_rule)
    for n, g in enumerate(gs, 1):
        per = [x for x in g['items'] if x['kind'] == '人物' and not x.get('context')]
        by = collections.defaultdict(list)
        for x in per:
            by[x['who']].append(x)
        who = set(by)
        ag = '全員' if who == set(ann) else f'{len(who)}人（{"・".join(NAME[w] for w in ann if w in who)}）'
        border = '境界' if any(len(v) > 1 for v in by.values()) else ''
        ctx = '／'.join(sorted({f"{NAME[x['who']]}:{x['kind']}" for x in g['items'] if x.get('context') and x['who'] not in who}))
        memo = '／'.join(f"{NAME[x['who']]}:{x['memo']}" for x in per if x['memo'])
        if any(x['unsure'] for x in per):
            memo = ('（？付きの記入あり）' + memo)
        wkid = '／'.join(x['ident'] for x in by.get('wk', []) if x['ident'])
        cells = [n, '／'.join(x['quote'] for x in by.get('wk', [])) if 'wk' in ann else '（付けていない）',
                 '／'.join(x['quote'] for x in by.get('ota', [])) if 'ota' in ann else '（付けていない）',
                 '／'.join(x['quote'] for x in by.get('ito', [])) if 'ito' in ann else '（付けていない）',
                 ag, border, ctx, memo, '採る' if ag == '全員' and not border else '', '', wkid, '']
        ws.append(cells)
        r = ws.max_row
        for c in ws[r]:
            c.alignment = WRAP
        ws.cell(r, 5).fill = GRN if ag == '全員' else RED
        for col in (9, 10, 12):
            ws.cell(r, col).fill = YEL
        dv_rule.add(ws.cell(r, 9))
    for col, wdt in zip('ABCDEFGHIJKL', (5, 22, 22, 22, 14, 6, 20, 30, 9, 16, 16, 24)):
        ws.column_dimensions[col].width = wdt
    ws.freeze_panes = 'A4'
wb.save(OUT)
print('saved', OUT)
for r in summ.iter_rows(values_only=True):
    print(r)
