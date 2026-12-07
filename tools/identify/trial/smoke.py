#!/usr/bin/env python3
"""One biography against one vendor, to see that the connection and the runner work (not part of the trial).

  smoke.py --provider openai --model MODEL_ID [--options JSON]

The biography is AIND-D08057, which is not one of the ten of the trial. Results go to ~/aind_smoke/<provider>/.
The key is read from the environment and is never printed.
"""
import os, sys, json, argparse, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
RECORD = 'AIND-D08057'
MENTIONS = [{'id': 'm1', 'quote': 'الشهاب أحمد', 'role': 'son'},
            {'id': 'm2', 'quote': 'الضياء العفيفي', 'role': 'examined the subject'},
            {'id': 'm3', 'quote': 'للكمال الدميري', 'role': 'patron'},
            {'id': 'm4', 'quote': 'ولده', 'role': 'son, student'}]

ap = argparse.ArgumentParser()
ap.add_argument('--provider', required=True); ap.add_argument('--model', required=True); ap.add_argument('--options', default='{}')
a = ap.parse_args()
base = os.path.join(os.path.expanduser('~'), 'aind_smoke')
out = os.path.join(base, a.provider); os.makedirs(out, exist_ok=True)
inp = os.path.join(base, RECORD + '.json')
if not os.path.exists(inp):
    import make_input
    from toolbox import Toolbox
    json.dump(make_input.build(Toolbox(), RECORD, MENTIONS), open(inp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
r = subprocess.run([sys.executable, os.path.join(HERE, 'run_identify.py'), '--provider', a.provider, '--model', a.model,
                    '--label', 'smoke', '--out', out, '--options', a.options, '--redo', inp], capture_output=True, text=True)
print(r.stdout.strip()); print(r.stderr.strip()[-3000:])
res = os.path.join(out, RECORD + '.json')
if os.path.exists(res):
    d = json.load(open(res, encoding='utf-8'))
    print('--- summary (paste this back) ---')
    for k in ('failure', 'problems', 'n_calls', 'n_refused', 'seconds'):
        print(k + ':', json.dumps(d.get(k), ensure_ascii=False)[:700])
    def total(o):                                           # every number under a key that names tokens, summed over the turns
        t = {}
        def walk(x, pre=''):
            for k, v in x.items():
                if isinstance(v, dict): walk(v, pre + k + '.')
                elif isinstance(v, (int, float)): t[pre + k] = t.get(pre + k, 0) + v
        for u in o or []:
            if isinstance(u, dict): walk(u)
        return t
    print('turns:', len(d.get('usage') or []), '| token totals:', json.dumps(total(d.get('usage')), ensure_ascii=False))
    print('model reported:', d['provenance'].get('model_reported'))
    for x in ((d.get('answer') or {}).get('results') or []):
        print(' ', x.get('mention'), x.get('verdict'), x.get('id') or x.get('registry_id') or '', x.get('certainty') or '')
