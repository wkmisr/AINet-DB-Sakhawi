#!/usr/bin/env python3
"""End-to-end check of the trial scripts with a scripted model (no network, no API keys):
input building, the tool loop, the limit on tool calls, repair of a malformed answer, the check that IDs
come from tools, the blind sheet, the weights and the scores.     python3 tools/identify/trial/test_flow.py
The two biographies used here are not among the ten trial biographies; the "truth" below is for the
arithmetic only and is no ruling."""
import os, sys, csv, json, tempfile, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from toolbox import Toolbox
import make_input, run_identify, results
from providers import Mock

PY = sys.executable
tb = Toolbox()
tmp = tempfile.mkdtemp(prefix='aind_trial_')
inp_dir = os.path.join(tmp, 'inputs'); os.makedirs(inp_dir)
SPEC = {'AIND-D06501': [{'id': 'm1', 'quote': 'الذي قبله', 'role': 'brother'}],
        'AIND-D08057': [{'id': 'm1', 'quote': 'الشهاب أحمد', 'role': 'son'},
                        {'id': 'm2', 'quote': 'الضياء العفيفي', 'role': 'examined the subject'},
                        {'id': 'm3', 'quote': 'للكمال الدميري', 'role': 'patron'},
                        {'id': 'm4', 'quote': 'ولده', 'role': 'son, student'}]}
inputs = {}
for rid, ms in SPEC.items():
    inputs[rid] = make_input.build(tb, rid, ms)
    assert not inputs[rid]['not_marked'], inputs[rid]['not_marked']
    assert all(f'⟦{m["id"]}⟧' in inputs[rid]['text'] for m in ms)
    json.dump(inputs[rid], open(os.path.join(inp_dir, rid + '.json'), 'w', encoding='utf-8'), ensure_ascii=False)
msg = make_input.user_message(inputs['AIND-D06501'])
assert 'AIND-D06500' in msg and 'neighbour:before' in msg, 'the pre-search must offer the entry before'
# out-of-scope list: nothing is marked until WK approves a row; an approved form marks only a whole mention
import aind_names
oos_ms = lambda: [{'id': 'm1', 'quote': 'ابن أميلة', 'role': 'gave an ijaza'}, {'id': 'm2', 'quote': 'النشاوري', 'role': 'gave an ijaza'}]
assert not any(m.get('out_of_scope_list') for m in make_input.build(tb, 'AIND-D00279', oos_ms())['mentions'])
tb.ix.use_out_of_scope(aind_names.load_out_of_scope(statuses=('proposed', 'approved')))
got = make_input.build(tb, 'AIND-D00279', oos_ms())
assert got['mentions'][0]['out_of_scope_list'].startswith('TMP-P-000125 '), got['mentions'][0]
assert 'out_of_scope_list' not in got['mentions'][1], 'a bare nisba has no match form'
assert 'on the out-of-scope list: TMP-P-000125' in make_input.user_message(got)
assert tb.ix.out_of_scope_match('وابن أميلة') and not tb.ix.out_of_scope_match('ابن أميلة السبكي')
assert any(r.get('out_of_scope_list') for r in tb.call('authority', {'query': 'الصدر الميدومي'}))
tb.ix.use_out_of_scope()
print('inputs ok')

system = run_identify.system_prompt(8)
assert '{{' not in system and 'AIND-D01068' in system

def ans(rid, rs):
    return json.dumps({'record': rid, 'guideline': 'identification/0.1', 'results': rs}, ensure_ascii=False)
ident = lambda m, i: {'mention': m, 'verdict': 'identified', 'id': i, 'certainty': 'high', 'basis': ['nasab', 'laqab'],
                      'evidence': [{'entry': i, 'quote': 'x'}], 'checks': ['read']}
nf = lambda m: {'mention': m, 'verdict': 'not_found', 'checks': ['names', 'variants', 'text', 'authority']}
und = lambda m, i: {'mention': m, 'verdict': 'undetermined', 'checks': ['read'], 'candidates': [{'id': i, 'for': 'a', 'against': 'b'}]}
same = lambda m, o: {'mention': m, 'verdict': 'same_as_mention', 'same_as': o}
read = lambda i: ('read', {'id': i})
find = ('search_names', {'query': 'أحمد بن محمد بن علي بن حسن الحجازي'})

def run(label, scripts, max_calls=8):
    out = os.path.join(tmp, 'runs', label); os.makedirs(out)
    recs = {}
    for rid, script in scripts.items():
        prov = Mock('mock', {'script': script})
        answer, problems, log, usage, model, secs = run_identify.run_one(prov, tb, inputs[rid], max_calls, system)
        recs[rid] = {'record': rid, 'label': label, 'answer': answer, 'problems': problems, 'tool_log': log,
                     'n_calls': sum(1 for x in log if not x.get('refused')), 'n_refused': sum(1 for x in log if x.get('refused')),
                     'usage': usage, 'seconds': secs, 'prov': prov}
        json.dump({k: v for k, v in recs[rid].items() if k != 'prov'}, open(os.path.join(out, rid + '.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    return recs

# A: everything right; D01411 is reached by an extra search (it is not in the pre-search)
assert 'AIND-D01411' not in {c['id'] for c in inputs['AIND-D08057']['presearch']['m1']}
A = run('A', {'AIND-D06501': [{'calls': [read('AIND-D06500')]}, {'text': ans('AIND-D06501', [ident('m1', 'AIND-D06500')])}],
              'AIND-D08057': [{'calls': [find, read('AIND-D01411'), read('AIND-D09470')]},
                              {'text': '```json\n' + ans('AIND-D08057', [ident('m1', 'AIND-D01411'), nf('m2'), ident('m3', 'AIND-D09470'), same('m4', 'm1')]) + '\n```'}]})
assert A['AIND-D08057']['problems'] == [] and A['AIND-D08057']['n_calls'] == 3
# B: a wrong link on m3, undetermined on m1; reads the right entry for m1 and still does not link it
B = run('B', {'AIND-D06501': [{'text': ans('AIND-D06501', [ident('m1', 'AIND-D06500')])}],
              'AIND-D08057': [{'calls': [find, read('AIND-D01411'), read('AIND-D08518')]},
                              {'text': ans('AIND-D08057', [und('m1', 'AIND-D01411'), nf('m2'), ident('m3', 'AIND-D08518'), nf('m4')])}]})
# C: first answer is not JSON, then repaired; an ID no tool returned is reported; the limit on calls is enforced
C = run('C', {'AIND-D06501': [{'text': 'I think it is the entry before.'}, {'text': ans('AIND-D06501', [ident('m1', 'AIND-D06500')])}],
              'AIND-D08057': [{'calls': [read('AIND-D09470'), read('AIND-D09471'), read('AIND-D09472'), read('AIND-D09473'), read('AIND-D09474')]},
                              {'text': ans('AIND-D08057', [ident('m1', 'AIND-D00001'), nf('m2'), ident('m3', 'AIND-D09470'), same('m4', 'm1')])},
                              {'text': ans('AIND-D08057', [nf('m1'), nf('m2'), ident('m3', 'AIND-D09470'), same('m4', 'm1')])}]}, max_calls=1)
assert C['AIND-D06501']['prov'].seen[1][0] == 'nudge' and C['AIND-D06501']['problems'] == []
assert C['AIND-D08057']['n_calls'] == 4 and C['AIND-D08057']['n_refused'] == 1, 'limit = 1 per mention × 4 mentions'
assert any('AIND-D00001 was not returned' in x for x in C['AIND-D08057']['prov'].seen[-1][1].split('\n')), 'ID not from a tool must be reported'
assert C['AIND-D08057']['problems'] == []
print('runs ok')

# the current pipeline picked up m1 and m3 of D08057 only, and D06501 m1
base = os.path.join(tmp, 'runs', 'current'); os.makedirs(base)
json.dump({'record': 'AIND-D06501', 'results': [ident('m1', 'AIND-D06500')]}, open(os.path.join(base, 'AIND-D06501.json'), 'w'))
json.dump({'record': 'AIND-D08057', 'results': [nf('m1'), ident('m3', 'AIND-D09470')]}, open(os.path.join(base, 'AIND-D08057.json'), 'w'))
adj = os.path.join(tmp, 'adjudication')
R = ['--inputs', inp_dir] + sum([['--run', f'{l}={os.path.join(tmp, "runs", l)}'] for l in 'ABC'], []) + ['--baseline', base]
o = subprocess.run([PY, os.path.join(HERE, 'adjudication.py')] + R + ['--rate', '0.5', '--seed', '1', '--out', adj], capture_output=True, text=True)
assert o.returncode == 0, o.stderr
pop = json.load(open(adj + '.population.json'))
st = {(p['record'], p['mention']): p for p in pop['mentions']}
assert st[('AIND-D06501', 'm1')]['stratum'] == 'unanimous' and st[('AIND-D08057', 'm2')]['stratum'] == 'unanimous'
assert all(st[('AIND-D08057', m)]['stratum'] == 'differs' for m in ('m1', 'm3', 'm4'))
rows = list(csv.DictReader(open(adj + '.tsv', encoding='utf-8'), delimiter='\t'))
assert not any(l in json.dumps(rows, ensure_ascii=False) for l in ('"A"', '"B"', '"C"', 'current')), 'the sheet must not name the runs'
TRUTH = {('AIND-D06501', 'm1'): ('identified', 'AIND-D06500'), ('AIND-D08057', 'm1'): ('identified', 'AIND-D01411'),
         ('AIND-D08057', 'm2'): ('not_found', ''), ('AIND-D08057', 'm3'): ('identified', 'AIND-D09470'),
         ('AIND-D08057', 'm4'): ('identified', 'AIND-D01411')}
keyf = json.load(open(adj + '.key.json'))
for r in rows:                                   # one row answered by option number, the rest spelled out
    t = TRUTH[(r['record'], r['mention'])]
    n = next((k.split()[-1] for k, v in keyf.items() if k.startswith(f"{r['record']} {r['mention']} ") and v['key'] == (t[0] + (' ' + t[1] if t[1] else ''))), None)
    if r['mention'] == 'm3' and n:
        r['choose'] = n
    else:
        r['truth_verdict'], r['truth_id'] = t
with open(adj + '.tsv', 'w', encoding='utf-8', newline='') as fh:
    w = csv.DictWriter(fh, list(rows[0]), delimiter='\t'); w.writeheader(); w.writerows(rows)
o = subprocess.run([PY, os.path.join(HERE, 'score.py')] + R + ['--adjudication', adj, '--close', '0'], capture_output=True, text=True)
assert o.returncode == 0, o.stderr
print(o.stdout)
line = lambda name: [x.strip() for x in next(l for l in o.stdout.splitlines() if l.startswith('| ' + name)).split('|')[2:-1]]
w1 = st[('AIND-D06501', 'm1')]['weight']          # 2.0 if sampled, 0 if not
assert line('WRONG LINK') == ['0', '1.0', '0', '0'], line('WRONG LINK')
assert line('correct link')[0] == f'{3 + w1:.1f}' and line('correct link')[3] == f'{1 + w1:.1f}', line('correct link')
assert line('entry exists, answered not_found')[1:3] == ['1.0', '2.0'], line('entry exists')
assert line('correct link not in the pre-search')[0] == '2.0' and line('read the right entry, answered otherwise')[1] == '2.0'
assert 'Main: **A**' in o.stdout and 'Verifier: **C**' in o.stdout
print('adjudication and scores ok;', tmp)
