#!/usr/bin/env python3
"""Check of cascade.py, verify_choice.py and align_current.py with a scripted model (no network, no keys).
    python3 tools/identify/trial/test_cascade_verify.py
The biographies used are not among the ten trial biographies; the answers below are for the mechanics only."""
import os, sys, csv, json, tempfile, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from toolbox import Toolbox, TOOLS
import make_input, cascade, verify_choice, results
from providers import Mock
import silver

PY = sys.executable
TRIAL = silver.EXCLUDE
tb = Toolbox()
tmp = tempfile.mkdtemp(prefix='aind_cascade_')
inp_dir = os.path.join(tmp, 'inputs'); os.makedirs(inp_dir)
SPEC = {'AIND-D06501': [{'id': 'm1', 'quote': 'الذي قبله', 'role': 'brother'}],
        'AIND-D07228': [{'id': 'm1', 'quote': 'صاحبنا ابن فهد', 'role': 'mentioned'},
                        {'id': 'm2', 'quote': 'أبو البقاء بن الضياء', 'role': 'mentioned'}]}
assert not set(SPEC) & TRIAL
for rid, ms in SPEC.items():
    inp = make_input.build(tb, rid, ms)
    assert not inp['not_marked'], (rid, inp['not_marked'])
    json.dump(inp, open(os.path.join(inp_dir, rid + '.json'), 'w', encoding='utf-8'), ensure_ascii=False)
inputs = results.load_inputs(inp_dir)

ident = lambda m, i, rej=(): {'mention': m, 'verdict': 'identified', 'id': i, 'certainty': 'high', 'basis': ['pointer'],
                              'evidence': [{'entry': i, 'quote': 'x'}], 'checks': ['read'],
                              'rejected': [{'id': r, 'reason': 'dates'} for r in rej]}
nf = lambda m: {'mention': m, 'verdict': 'not_found', 'checks': ['names', 'variants', 'text', 'authority']}
und = lambda m: {'mention': m, 'verdict': 'undetermined', 'checks': ['read'], 'candidates': [{'id': 'AIND-D09211', 'for': 'a', 'against': 'b'}]}


def put(label, answers, usage=None):
    d = os.path.join(tmp, 'runs', label); os.makedirs(d)
    for rid, rs in answers.items():
        rec = {'record': rid, 'label': label, 'answer': {'record': rid, 'results': rs}, 'problems': [], 'tool_log': [],
               'n_calls': 1, 'usage': usage or [{'input_tokens': 1000, 'output_tokens': 100}], 'seconds': 1.0,
               'provenance': {'provider': 'anthropic', 'model_requested': 'claude-haiku-5-5'}}
        json.dump(rec, open(os.path.join(d, rid + '.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    return d

# two low runs: agree on D06501 m1 (identified) and D07228 m2 (not_found / not_found); split on D07228 m1
X = put('X', {'AIND-D06501': [ident('m1', 'AIND-D06500')], 'AIND-D07228': [ident('m1', 'AIND-D09211'), nf('m2')]})
Y = put('Y', {'AIND-D06501': [ident('m1', 'AIND-D06500')], 'AIND-D07228': [und('m1'), nf('m2')]})
parts = cascade.split(inputs, results.load_run(X), results.load_run(Y))
assert parts == {'AIND-D06501': (['m1'], []), 'AIND-D07228': (['m2'], ['m1'])}, parts
op = os.path.join(tmp, 'inputs_open')
o = subprocess.run([PY, os.path.join(HERE, 'cascade.py'), 'open', '--inputs', inp_dir, '--low', 'X=' + X, '--low', 'Y=' + Y, '--out', op],
                   capture_output=True, text=True); assert o.returncode == 0, o.stderr
assert sorted(os.listdir(op)) == ['AIND-D07228.json'], os.listdir(op)
oi = json.load(open(os.path.join(op, 'AIND-D07228.json'), encoding='utf-8'))
assert [m['id'] for m in oi['mentions']] == ['m1'] and '⟦m2⟧' not in oi['text'] and '⟦m1⟧' in oi['text']
U = put('U', {'AIND-D07228': [ident('m1', 'AIND-D05979')]})
mg = os.path.join(tmp, 'runs', 'XY_U')
o = subprocess.run([PY, os.path.join(HERE, 'cascade.py'), 'merge', '--inputs', inp_dir, '--low', 'X=' + X, '--low', 'Y=' + Y,
                    '--upper', U, '--label', 'X+Y>U', '--out', mg], capture_output=True, text=True); assert o.returncode == 0, o.stderr
c = results.conclusions(results.load_run(mg)['AIND-D07228'])
assert c['m1']['id'] == 'AIND-D05979' and c['m2']['verdict'] == 'not_found', c
m = json.load(open(os.path.join(mg, 'AIND-D07228.json'), encoding='utf-8'))
assert len(m['usage']) == 3 and m['n_calls'] == 3, 'usage and calls of all three runs'
assert len(json.load(open(os.path.join(mg, 'AIND-D06501.json')))['usage']) == 2, 'no upper run where nothing is open'
assert abs(cascade.usd(m, {'claude-haiku-5-5': {'input': 1, 'cache_read': 0.1, 'cache_write': 1.25, 'output': 5}}) - 3 * 0.0015) < 1e-9
print('cascade ok')

# verification of the merged run
vd = os.path.join(tmp, 'verify')
o = subprocess.run([PY, os.path.join(HERE, 'verify_choice.py'), 'make', '--inputs', inp_dir, '--run', 'XYU=' + mg, '--out', vd, '--top', '3'],
                   capture_output=True, text=True); assert o.returncode == 0, o.stderr
assert sorted(os.listdir(os.path.join(vd, 'choice'))) == ['AIND-D06501.m1.json', 'AIND-D07228.m1.json']
assert os.listdir(os.path.join(vd, 'renew')) == ['AIND-D07228.json']
v = json.load(open(os.path.join(vd, 'choice', 'AIND-D07228.m1.json'), encoding='utf-8'))
ids = [x['id'] for x in v['candidates']]
assert 'AIND-D05979' in ids and len(ids) == len(set(ids)) and '⟦m2⟧' not in v['text'] and '⟦m1⟧' in v['text']
msg = verify_choice.user_message(v)
assert '{{' not in msg and 'none of these' in msg and all(i in msg for i in ids)
assert 'identified' not in msg and 'AIND-D05979 |' in msg, 'the candidates are listed, the main verdict is not'
sysm = verify_choice.system_prompt(); assert '{{' not in sysm and 'صاحبنا ابن فهد' in sysm
key = json.load(open(os.path.join(vd, 'key.json')))['mentions']
assert key['AIND-D07228.m1']['id'] == 'AIND-D05979' and key['AIND-D07228.m2']['verdict'] == 'not_found'
tools = [t for t in TOOLS if t['name'] in verify_choice.VERIFY_TOOLS]
va = lambda rid, mid, ch, **k: json.dumps(dict({'record': rid, 'mention': mid, 'choice': ch}, **k))
# a tool that is not allowed is refused; a choice outside the list is sent back once; then a valid answer
prov = Mock('mock', {'script': [{'calls': [('search_names', {'query': 'ابن فهد'}), ('read', {'id': 'AIND-D05979'})]},
                                {'text': va('AIND-D07228', 'm1', 'AIND-D00001', certainty='high')},
                                {'text': va('AIND-D07228', 'm1', 'AIND-D05979', certainty='high', basis=['convention'])}]})
ans, probs, log, usage, model, secs = verify_choice.run_one(prov, tb, v, 8, sysm, tools)
assert log[0].get('refused') and not log[1].get('refused') and prov.seen[2][0] == 'nudge', log
assert ans['choice'] == 'AIND-D05979' and not [p for p in probs if not p.startswith('schema: not checked')], probs
vr = os.path.join(vd, 'runs', 'V'); os.makedirs(vr)
for name, ch in (('AIND-D07228.m1', 'AIND-D05979'), ('AIND-D06501.m1', 'none')):
    r, mi = name.split('.')
    json.dump({'record': r, 'mention': mi, 'answer': {'record': r, 'mention': mi, 'choice': ch}}, open(os.path.join(vr, name + '.json'), 'w'))
rn = put('renew', {'AIND-D07228': [nf('m2')]})
o = subprocess.run([PY, os.path.join(HERE, 'verify_choice.py'), 'compare', '--dir', vd, '--vrun', vr, '--renew', rn],
                   capture_output=True, text=True); assert o.returncode == 0, o.stderr
rows = {(r['record'], r['mention']): r for r in csv.DictReader(open(os.path.join(vd, 'agreement.tsv'), encoding='utf-8'), delimiter='\t')}
assert rows[('AIND-D07228', 'm1')]['agree'] == 'yes' and rows[('AIND-D06501', 'm1')]['agree'] == 'no'
assert rows[('AIND-D07228', 'm2')]['agree'] == 'yes'
print('verification ok')

# the current pipeline: the reviewed record of AIND-D07228 stands in for its output
xml = [f for f in __import__('glob').glob(os.path.join(silver.HERE, '..', '..', '..', 'Individuals', '*', 'AIND-D07228_*.xml'))]
assert xml
cur = os.path.join(tmp, 'runs', 'current')
o = subprocess.run([PY, os.path.join(HERE, 'align_current.py'), '--inputs', inp_dir, '--xml'] + xml + ['--out', cur],
                   capture_output=True, text=True); assert o.returncode == 0, o.stderr
b = results.conclusions(results.load_run(cur)['AIND-D07228'])
assert b['m1']['id'] == 'AIND-D05979', b
rep = list(csv.DictReader(open(os.path.join(cur, 'align_report.tsv'), encoding='utf-8'), delimiter='\t'))
assert any(r['record'] == 'AIND-D06501' and r['status'] == 'no record from the current pipeline' for r in rep)
assert any(r['status'] == 'in the record, no mention of the input' for r in rep)
print(o.stdout.strip()); print('alignment ok;', tmp)
