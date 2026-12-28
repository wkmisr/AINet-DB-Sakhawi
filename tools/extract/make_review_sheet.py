#!/usr/bin/env python3
"""見落とし・余分の一覧（review_local.tsv）から、WK が判定を書き込む xlsx を作る。本文の語句を含むので、様式のある端末の外に出さない。

  python3 -I tools/extract/make_review_sheet.py REVIEW_LOCAL.tsv OUT.xlsx [--run H] [--kind person]
"""
import sys, csv
import openpyxl
from openpyxl.styles import Alignment, Font
from openpyxl.worksheet.datavalidation import DataValidation

a = sys.argv[1:]
src, out = a[0], a[1]
run = a[a.index('--run') + 1] if '--run' in a else 'H'
kind = a[a.index('--kind') + 1] if '--kind' in a else 'person'
rows = [r for r in csv.DictReader(open(src, encoding='utf-8'), delimiter='\t') if r['run'] == run and r['kind'] == kind]
wb = openpyxl.Workbook()
for what, title, choices in (('extra', 'モデルだけが拾った', '正しい（人が拾わなかっただけ）,誤り（拾うべきでない）,範囲がおかしい,保留'),
                             ('missed', 'モデルが落とした', '拾うべきだった,拾わなくてよい,保留')):
    ws = wb.active if what == 'extra' else wb.create_sheet()
    ws.title = title
    ws.append(['伝記', '語句（本文どおり）', '付け手の数' if what == 'missed' else '', '相手側で重なる種類', '判定', 'メモ'])
    for c in ws[1]:
        c.font = Font(bold=True)
    for r in sorted((r for r in rows if r['what'] == what), key=lambda r: r['record']):
        ws.append([r['record'], r['quote'], r['annotators'] if what == 'missed' else '', r['overlapping_kinds_on_the_other_side'], '', ''])
    dv = DataValidation(type='list', formula1='"' + choices + '"', allow_blank=True)
    ws.add_data_validation(dv); dv.add(f'E2:E{max(ws.max_row, 2)}')
    for row in ws.iter_rows(min_row=2, min_col=2, max_col=2):
        row[0].alignment = Alignment(horizontal='right', readingOrder=2, wrap_text=True); row[0].font = Font(size=16)
    for col, w in zip('ABCDEF', (14, 60, 10, 22, 30, 40)):
        ws.column_dimensions[col].width = w
wb.save(out)
print(f'{run} {kind}: 余分 {sum(r["what"] == "extra" for r in rows)} 行、見落とし {sum(r["what"] == "missed" for r in rows)} 行 → {out}')
