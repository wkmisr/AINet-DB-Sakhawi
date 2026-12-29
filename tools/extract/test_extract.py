#!/usr/bin/env python3
"""End-to-end check without any network: a made-up form with three annotators, a scripted model, the scorer.
The text is the invented example of the prompt; no biography of the trial is used.

  python3 tools/extract/test_extract.py
"""
import os, sys, re, json, csv, tempfile, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import openpyxl
import run_extract
from locate import locate_items

prompt = run_extract.system_prompt()
TEXT = re.search(r'`AIND-D00000` «(.+?)»\n', prompt, re.S).group(1)
EXAMPLE = json.loads(re.search(r'```\n(\{"record": "AIND-D00000".+?)\n```', prompt, re.S).group(1))
inp = {'record': 'AIND-D00000', 'text': TEXT}
assert run_extract.check(EXAMPLE, inp) == [], run_extract.check(EXAMPLE, inp)        # the prompt's own example passes its check
spans, flags = locate_items(TEXT, EXAMPLE['items'])
assert not any(flags) and all(spans), flags
assert spans[3][0] > spans[2][0] and spans[3][1] == spans[2][1], 'القرآن is found inside the event before it'

tmp = tempfile.mkdtemp(prefix='aind_extract_')


def form(path, rows):
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = '01_D00000'
    ws['A1'], ws['B1'] = 'ID', 'AIND-D00000'
    ws['A2'] = TEXT
    for c, h in enumerate(['行', '種類', '本文の語句（コピー）', '関係・出来事の種類', '相手', '年・地名など', '肯定／否定', '備考'], 1):
        ws.cell(3, c, h)
    for i, (kind, quote) in enumerate(rows, 1):
        ws.cell(3 + i, 1, i); ws.cell(3 + i, 2, kind); ws.cell(3 + i, 3, quote)
    wb.save(path)


A = [('人物', 'مني'), ('人物', 'الشرف السبكي'), ('人物', 'ابن فهد'), ('地名', 'بالقاهرة'), ('年', 'سنة ست وثمانمائة'), ('年', 'سنة سبعين'),
     ('官職', 'قضاء منفلوط'), ('出来事', 'وحج'), ('人物評', 'كان خيرا'), ('その他', 'رجب')]
B = [('人物', 'مني'), ('人物', 'السبكي'), ('人物', 'ابن فهد'), ('地名', 'القاهرة'), ('地名', 'منفلوط'), ('年', 'سنة ست وثمانمائة'), ('出来事', 'وحج وجاور')]
C = [('人物', 'مني'), ('人物', 'الشرف السبكي'), ('年', 'سنة سبعين'), ('著作', 'القرآن')]
for name, rows in (('wk', A), ('a', B), ('b', C)):
    form(os.path.join(tmp, f'{name}.xlsx'), rows)

r = subprocess.run([sys.executable, os.path.join(HERE, 'make_input.py'), os.path.join(tmp, 'a.xlsx'), os.path.join(tmp, 'inputs')], capture_output=True, text=True)
assert r.returncode == 0, r.stderr
assert json.load(open(os.path.join(tmp, 'inputs', 'AIND-D00000.json'), encoding='utf-8'))['text'] == TEXT

# run 1: a wrong quote first, repaired on the nudge. run 2: the model's answer is not JSON at all.
bad = json.loads(json.dumps(EXAMPLE)); bad['items'][4]['quote'] = 'الشرف السبكى الكبير'
for label, script in (('M', [{'text': json.dumps(bad, ensure_ascii=False)}, {'text': '```json\n' + json.dumps(EXAMPLE, ensure_ascii=False) + '\n```'}]),
                      ('N', [{'text': 'I cannot.'}])):
    r = subprocess.run([sys.executable, os.path.join(HERE, 'run_extract.py'), '--provider', 'mock', '--model', 'mock-1', '--label', label,
                        '--out', os.path.join(tmp, 'runs', label), '--options', json.dumps({'script': script}),
                        os.path.join(tmp, 'inputs', 'AIND-D00000.json')], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
m = json.load(open(os.path.join(tmp, 'runs', 'M', 'AIND-D00000.json'), encoding='utf-8'))
assert m['repaired'] and len(m['answer']['items']) == 17 and not [p for p in m['problems'] if not p.startswith('schema: not checked')], m['problems']
n = json.load(open(os.path.join(tmp, 'runs', 'N', 'AIND-D00000.json'), encoding='utf-8'))
assert n['answer'] is None and n['problems']

r = subprocess.run([sys.executable, os.path.join(HERE, 'score_extract.py'), '--inputs', os.path.join(tmp, 'inputs'), '--out', os.path.join(tmp, 'scores'),
                    '--gold', 'wk=' + os.path.join(tmp, 'wk.xlsx'), '--gold', 'a=' + os.path.join(tmp, 'a.xlsx'), '--gold', 'b=' + os.path.join(tmp, 'b.xlsx'),
                    '--run', 'M=' + os.path.join(tmp, 'runs', 'M'), '--run', 'N=' + os.path.join(tmp, 'runs', 'N')], capture_output=True, text=True)
assert r.returncode == 0, r.stderr
rows = {(x['run'], x['kind']): x for x in csv.DictReader(open(os.path.join(tmp, 'scores', 'scores.tsv'), encoding='utf-8'), delimiter='\t')}
p = rows[('M', 'person')]
# persons: units السبكي (wk, a, b) and ابن فهد (wk, a); the model has both, and Mecca
assert (p['gold_any'], p['gold_maj'], p['gold_all'], p['R_maj'], p['P_any'], p['n_model']) == ('3', '3', '2', '1.000', '1.000', '3'), p
pl = rows[('M', 'place')]
# places: القاهرة (wk, a) and منفلوط (a only); the model has both, and Mecca
assert (pl['gold_any'], pl['gold_maj'], pl['R_any'], pl['P_maj']) == ('2', '1', '1.000', '0.333'), pl
ev = rows[('M', 'event')]
# events: one unit (wk «وحج», a «وحج وجاور»); the model's three events: two overlap it, «فحفظ القرآن» does not
assert (ev['gold_any'], ev['R_maj'], ev['n_model'], ev['P_any']) == ('1', '1.000', '3', '0.667'), ev
w = rows[('M', 'work')]
assert (w['gold_any'], w['gold_maj'], w['R_any'], w['R_maj']) == ('1', '0', '1.000', ''), w
mo = rows[('M', 'month')]
assert (mo['n_model'], mo['gold_any']) == ('1', '0') and rows[('M', 'ALL')]['n_model'] == '16', 'month items are not in ALL when the forms have none'
assert rows[('N', 'person')]['R_maj'] == '0.000' and rows[('N', 'ALL')]['n_model'] == '0'
kinds = open(os.path.join(tmp, 'scores', 'kinds.tsv'), encoding='utf-8').read()
assert 'その他\tNOT SCORED\twk\t1' in kinds
for name in ('scores.tsv', 'per_record.tsv', 'humans.tsv', 'kinds.tsv', 'cost.tsv', 'relations.tsv'):
    body = open(os.path.join(tmp, 'scores', name), encoding='utf-8').read()
    assert 'السبكي' not in body and 'القرآن' not in body, f'{name} must not carry text of the biography'
assert 'ALL' in open(os.path.join(tmp, 'scores', 'humans.tsv'), encoding='utf-8').read()
print('extraction flow ok;', tmp)

# a broken answer is asked again, and does not stop the run
import run_extract as _R   # noqa: E402
_i = {'record': 'X', 'text': 'قرأ على أبيه'}
_bad = {'record': 'X', 'items': [{'n': 1, 'kind': 'person', 'quote': 'أبيه', 'by': [1, 2]}], 'relations': []}
_good = {'record': 'X', 'items': [{'n': 1, 'kind': 'person', 'quote': 'أبيه'}], 'relations': []}
_m = lambda *a: _R.PROVIDERS['mock']('m', {'script': [{'text': json.dumps(x, ensure_ascii=False)} for x in a]})
assert _R.run_one(_m(_bad, _good), _i, 's')[0] == _good and _R.run_one(_m(_bad, _bad), _i, 's')[0] is None
assert 'FAILED: KeyError' in _R.providers.safely(lambda p: {}['x'])('a.json')
print('broken answers ok')
