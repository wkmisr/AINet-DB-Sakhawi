#!/usr/bin/env python3
"""Verification of a run (guideline sec. 9; design v5, sec. 7.1 step 5).

  verify_choice.py make    --inputs INPUTS --run A=runs/A --out verify/A [--top 5] [--seed 65]
  verify_choice.py run     --provider P --model M --out verify/A/runs/B verify/A/choice/*.json [--max-calls 8] [--workers 4]
  verify_choice.py compare --dir verify/A --vrun verify/A/runs/B [--renew runs/B_renew] [--out verify/A/agreement.tsv]

make
  For every mention that run A identified, writes verify/A/choice/<record>.<mention>.json: the biography with
  only that mention marked, and the candidates in random order — A's choice, the entries A rejected or kept
  standing, and the top of the pre-search (--top). Nothing says which one A chose: the key is in
  verify/A/key.json, which the verifier never sees.
  For every mention that A answered not_found or out_of_scope, writes verify/A/renew/<record>.json: the
  identification input with only those mentions. The verifier does the whole task again on them with
  run_identify.py (same prompt and tools as the main model, without its output).
  same_as_mention, undetermined and extraction_error are not verified by a model (they go to a person).

run
  The verifier gets prompts/verify_choice.*. It may use `read` and `neighbours` only. Its answer is checked
  against verify_choice.schema.json, and its choice must be a candidate, the target of a transfer candidate,
  `none` or `cannot_decide`. A faulty answer is sent back once for repair, as in run_identify.py.

compare
  One row per verified mention: A's answer, the verifier's answer, and whether they agree (same verdict and,
  for identified, the same id). Disagreements go to WK (guideline sec. 9).
"""
import os, sys, re, json, glob, time, random, argparse, datetime, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from results import load_inputs, load_run, conclusions, parse_runs
from cascade import open_input

PROMPTS = os.path.join(HERE, '..', 'prompts')
GUIDELINE = 'identification/0.1'
VERIFY_TOOLS = ('read', 'neighbours')


# ---- make ---------------------------------------------------------------------------------------

def only_mark(text, mid):
    """Keep the marks of one mention, take out every other mark."""
    return re.sub(r'⟦/?(m\d+)⟧', lambda m: m.group(0) if m.group(1) == mid else '', text)


def candidate_ids(head, presearch, top):
    ids = [head['id']]
    ids += [x.get('id') for x in head.get('rejected') or []]
    ids += [x.get('id') for x in head.get('candidates') or []]
    ids += [c['id'] for c in (presearch or [])[:top]]
    out = []
    for i in ids:
        if i and i.startswith('AIND-D') and i not in out:
            out.append(i)
    return out


def cmd_make(a):
    from toolbox import Toolbox
    tb = Toolbox()
    inputs = load_inputs(a.inputs)
    (label, run), = parse_runs([a.run]).items()
    rng = random.Random(a.seed)
    os.makedirs(os.path.join(a.out, 'choice'), exist_ok=True); os.makedirs(os.path.join(a.out, 'renew'), exist_ok=True)
    key, n = {}, collections.Counter()
    low = [{r: conclusions(x) for r, x in run_.items()} for run_ in parse_runs(a.low).values()] if a.low else []
    pick = random.Random(a.seed + 1)
    for rid in sorted(inputs):
        inp, con = inputs[rid], conclusions(run.get(rid))
        renew = set()
        for m in inp['mentions']:
            c = con.get(m['id'])
            v = c['verdict'] if c else 'no_answer'
            if c and c['via_same_as']:
                v = 'same_as_mention'                       # verified through the mention it points to
            n[v] += 1
            if v in ('not_found', 'out_of_scope'):
                renew.add(m['id'])
            if v != 'identified':
                continue
            # both cheap models gave this very entry: only a sample is checked, and every bare «ابن فلان» (the kind that did go wrong)
            if low and all(((x.get(rid) or {}).get(m['id']) or {}).get('id') == c['id'] for x in low) \
                    and not re.fullmatch(r'[وفبلك]*(?:ابن|بن) \S+', m['quote'].strip()) and pick.random() >= a.sample:
                key[f"{rid}.{m['id']}"] = {'run': label, 'verdict': 'identified', 'id': c['id'], 'certainty': c['head'].get('certainty'), 'unchecked': True}
                n['two agree, not checked'] += 1
                continue
            ids = candidate_ids(c['head'], inp['presearch'].get(m['id']), a.top)
            cands = []
            for i in ids:
                try:
                    cands.append(tb.head(i))
                except KeyError:                              # an ID the index does not know: the run's answer is shown as is
                    cands.append({'id': i, 'heading': '(not in the corpus index)'})
            rng.shuffle(cands)
            v_inp = {'record': rid, 'mention': m['id'], 'part': inp['part'], 'heading': inp['heading'],
                     'before': inp.get('before'), 'after': inp.get('after'), 'text': only_mark(inp['text'], m['id']),
                     'quote': m['quote'], 'role': m.get('role', ''), 'speaker': m.get('speaker') or 'narrator',
                     'candidates': cands}
            name = f"{rid}.{m['id']}"
            json.dump(v_inp, open(os.path.join(a.out, 'choice', name + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            key[name] = {'run': label, 'verdict': 'identified', 'id': c['id'], 'certainty': c['head'].get('certainty'),
                         'n_candidates': len(cands)}
        if renew:
            json.dump(open_input(inp, renew), open(os.path.join(a.out, 'renew', rid + '.json'), 'w', encoding='utf-8'),
                      ensure_ascii=False, indent=1)
            for mid in renew:
                key[f'{rid}.{mid}'] = {'run': label, 'verdict': con[mid]['verdict'], 'id': None}
    json.dump({'run': label, 'top': a.top, 'seed': a.seed, 'mentions': key}, open(os.path.join(a.out, 'key.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print(f'{label}: ' + ', '.join(f'{k} {v}' for k, v in sorted(n.items())) +
          f"; choice inputs {sum(1 for k in key.values() if k['verdict'] == 'identified')}, "
          f"renew mentions {sum(1 for k in key.values() if k['verdict'] != 'identified')}")


# ---- run ----------------------------------------------------------------------------------------

def render(template, d):
    """The two templates use {{name}}, {{#candidates}} … {{/candidates}} and, inside it, {{#status}} … {{/status}}."""
    def block(m):
        items = d.get(m.group(1)) or []
        out = []
        for it in items:
            body = re.sub(r'\{\{#status\}\}(.*?)\{\{/status\}\}', lambda s: s.group(1) if it.get('status') else '', m.group(2), flags=re.S)
            out.append(re.sub(r'\{\{(\w+)\}\}', lambda v: str(it.get(v.group(1), '')), body))
        return ''.join(out)
    t = re.sub(r'\{\{#(\w+)\}\}\n?(.*?)\{\{/\1\}\}\n?', block, template, flags=re.S)
    return re.sub(r'\{\{(\w+)\}\}', lambda v: str(d.get(v.group(1), '')), t)


def system_prompt():
    s = open(os.path.join(PROMPTS, 'verify_choice.system.md'), encoding='utf-8').read()
    conv = open(os.path.join(PROMPTS, 'conventions.md'), encoding='utf-8').read()
    return s.replace('{{CONVENTIONS}}', conv)


def user_message(v):
    t = open(os.path.join(PROMPTS, 'verify_choice.user.template.md'), encoding='utf-8').read()
    b, f = v.get('before') or {}, v.get('after') or {}
    cands = [dict(c, heading=c['heading'][:160]) for c in v['candidates']]           # as in the pre-search of the main task
    d = dict(v, candidates=cands, before_id=b.get('id', '(none)'), before_heading=b.get('heading', '')[:160],
             after_id=f.get('id', '(none)'), after_heading=f.get('heading', '')[:160])
    return render(t, d)


def check(answer, v):
    problems = []
    try:
        import jsonschema
        schema = json.load(open(os.path.join(PROMPTS, 'verify_choice.schema.json'), encoding='utf-8'))
        V = getattr(jsonschema, 'Draft202012Validator', None) or jsonschema.Draft7Validator
        for e in V(schema).iter_errors(answer):
            problems.append('schema: ' + '/'.join(str(x) for x in e.absolute_path) + ': ' + e.message[:200])
    except ImportError:
        problems.append('schema: not checked (the jsonschema package is not installed)')
    except Exception as e:
        problems.append(f'schema: not checked ({type(e).__name__}: {e})')
    if not isinstance(answer, dict):
        return problems + ['not an object']
    if answer.get('record') != v['record'] or answer.get('mention') != v['mention']:
        problems.append(f"record / mention: expected {v['record']} {v['mention']}, got {answer.get('record')} {answer.get('mention')}")
    allowed = {c['id'] for c in v['candidates']} | {c['target'] for c in v['candidates'] if c.get('target')} | {'none', 'cannot_decide'}
    if answer.get('choice') not in allowed:
        problems.append(f"choice {answer.get('choice')} is not among the candidates")
    if answer.get('choice', '').startswith('AIND-D') and not answer.get('certainty'):
        problems.append('a candidate was chosen without certainty')
    return problems


def run_one(provider, tb, v, max_calls, system, tools):
    from run_identify import parse_answer
    allowed = {t['name'] for t in tools}
    log, usage, t0 = [], [], time.time()
    turn = provider.start(system, user_message(v), tools)
    repaired, model = False, turn.get('model')
    while True:
        usage.append(turn.get('usage', {}))
        if turn['calls']:
            results = []
            for cid, name, args in turn['calls']:
                if len(log) >= max_calls:
                    out = {'error': 'The limit on tool calls is used up. Answer now as the evidence stands.'}
                    log.append({'n': len(log) + 1, 'tool': name, 'args': args, 'refused': True})
                elif name not in allowed:
                    out = {'error': f'The tool {name} is not available in the verification.'}
                    log.append({'n': len(log) + 1, 'tool': name, 'args': args, 'refused': True})
                else:
                    out = tb.call(name, args)
                    log.append({'n': len(log) + 1, 'tool': name, 'args': args, 'result': out})
                results.append((cid, name, json.dumps(out, ensure_ascii=False)))
            if len(log) > max_calls + 20:
                return None, ['the model kept calling tools after the limit'], log, usage, model, time.time() - t0
            turn = provider.answer(results); continue
        try:
            answer = parse_answer(turn['text']); problems = check(answer, v)
        except (ValueError, json.JSONDecodeError) as e:
            answer, problems = None, [f'not JSON: {e}']
        hard = [p for p in problems if not p.startswith('schema: not checked')]
        if hard and not repaired:
            repaired = True
            turn = provider.nudge('Your answer cannot be used as it stands:\n- ' + '\n- '.join(hard[:12]) +
                                  '\nReturn the complete JSON object again, corrected, and nothing else.')
            continue
        return answer, problems, log, usage, model, time.time() - t0


def cmd_run(a):
    from toolbox import Toolbox, TOOLS
    import providers
    from providers import PROVIDERS
    from run_identify import commit
    system = system_prompt()
    if a.dry_run:
        print(system); print('=' * 80); print(user_message(json.load(open(a.inputs[0], encoding='utf-8')))); return
    os.makedirs(a.out, exist_ok=True)
    tb, options = Toolbox(), json.loads(a.options)
    tools = [t for t in TOOLS if t['name'] in VERIFY_TOOLS]
    sha = commit()
    first = tb.ix.persons[0]['id']
    tb.call('read', {'id': first}); tb.call('neighbours', {'id': first})

    def one(path):
        v = json.load(open(path, encoding='utf-8'))
        name = f"{v['record']}.{v['mention']}"
        dest = os.path.join(a.out, name + '.json')
        if providers.done(dest) and not a.redo:
            return name + ' skipped (result exists)'
        prov = PROVIDERS[a.provider](a.model, dict(options))
        try:
            answer, problems, log, usage, model, secs = run_one(prov, tb, v, a.max_calls, system, tools); failure = None
        except RuntimeError as e:
            answer, problems, log, usage, model, secs, failure = None, [], [], [], None, 0, str(e)
        rec = {'record': v['record'], 'mention': v['mention'], 'answer': answer, 'problems': problems, 'failure': failure,
               'tool_log': log, 'n_calls': sum(1 for x in log if not x.get('refused')), 'n_refused': sum(1 for x in log if x.get('refused')),
               'usage': usage, 'seconds': round(secs, 1),
               'provenance': {'provider': a.provider, 'model_requested': a.model, 'model_reported': model, 'options': options,
                              'date': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
                              'guideline': GUIDELINE, 'task': 'verify_choice', 'max_calls': a.max_calls, 'commit': sha,
                              'input': os.path.basename(path)}}
        json.dump(rec, open(dest, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        return name + ' ' + ('FAILED: ' + failure[:300] if failure else
                              f"{(answer or {}).get('choice')}, {rec['n_calls']} calls, {rec['seconds']}s, problems: {len(problems)}")

    if a.workers <= 1:
        for p in a.inputs:
            print(one(p), flush=True)
    else:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(a.workers) as ex:
            for line in ex.map(providers.safely(one), a.inputs):
                print(line, flush=True)


# ---- compare ------------------------------------------------------------------------------------

def cmd_compare(a):
    import csv
    K = json.load(open(os.path.join(a.dir, 'key.json'), encoding='utf-8'))
    renew = load_run(a.renew) if a.renew else {}
    words = {}
    for f in glob.glob(os.path.join(a.dir, 'choice', '*.json')):
        v = json.load(open(f, encoding='utf-8')); words[f"{v['record']}.{v['mention']}"] = v['quote']
    for f in glob.glob(os.path.join(a.dir, 'renew', '*.json')):
        inp = json.load(open(f, encoding='utf-8'))
        words.update({f"{inp['record']}.{m['id']}": m['quote'] for m in inp['mentions']})
    rows, c = [], collections.Counter()
    for name, k in sorted(K['mentions'].items()):
        rid, mid = name.split('.')
        main = k['verdict'] + (' ' + k['id'] if k.get('id') else '')
        if k.get('unchecked'):
            c[(True, 'two agree, not checked')] += 1
            rows.append({'record': rid, 'mention': mid, 'words': words.get(name, ''), 'main': main, 'main_certainty': k.get('certainty') or '',
                         'verifier': '', 'verifier_certainty': '', 'agree': 'two'})
            continue
        if k['verdict'] == 'identified':
            p = os.path.join(a.vrun, name + '.json')
            ans = (json.load(open(p, encoding='utf-8')).get('answer') or {}) if os.path.exists(p) else {}
            ch = ans.get('choice')
            ver = ('identified ' + ch) if ch and ch.startswith('AIND-D') else (ch or 'no answer')
            cert = ans.get('certainty', '')
            agree = 'yes' if ch == k['id'] else 'no answer' if not ch else 'no'
        else:
            h = (conclusions(renew.get(rid)).get(mid) or {}) if a.renew else {}
            ver = (h.get('verdict', '') + (' ' + h['id'] if h.get('id') else '')) if h else ('not run' if not a.renew else 'no answer')
            cert = (h.get('head') or {}).get('certainty', '') if h else ''
            agree = '' if not h else 'yes' if h['verdict'] in ('not_found', 'out_of_scope') and k['verdict'] in ('not_found', 'out_of_scope') \
                else 'no'
        c[(k['verdict'] == 'identified', agree)] += 1
        rows.append({'record': rid, 'mention': mid, 'words': words.get(name, ''), 'main': main, 'main_certainty': k.get('certainty') or '',
                     'verifier': ver, 'verifier_certainty': cert, 'agree': agree})
    out = a.out or os.path.join(a.dir, 'agreement.tsv')
    with open(out, 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, list(rows[0]) if rows else ['record'], delimiter='\t'); w.writeheader(); w.writerows(rows)
    for (ident, agree), n in sorted(c.items()):
        print(f"{'identified' if ident else 'not_found / out_of_scope'} | agree: {agree or 'not run'} | {n}")
    print('written', out)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    m = sub.add_parser('make'); m.add_argument('--inputs', required=True); m.add_argument('--run', required=True, help='LABEL=DIR')
    m.add_argument('--out', required=True); m.add_argument('--top', type=int, default=5); m.add_argument('--seed', type=int, default=65)
    m.add_argument('--low', action='append', help='LABEL=DIR of a cheap run; where all give the same entry, only --sample of the mentions is checked')
    m.add_argument('--sample', type=float, default=0.1)
    r = sub.add_parser('run'); r.add_argument('inputs', nargs='+'); r.add_argument('--provider'); r.add_argument('--model')
    r.add_argument('--out'); r.add_argument('--max-calls', type=int, default=8); r.add_argument('--options', default='{}')
    r.add_argument('--redo', action='store_true'); r.add_argument('--workers', type=int, default=1); r.add_argument('--dry-run', action='store_true')
    c = sub.add_parser('compare'); c.add_argument('--dir', required=True); c.add_argument('--vrun', required=True)
    c.add_argument('--renew'); c.add_argument('--out')
    a = ap.parse_args()
    if a.cmd == 'run' and not a.dry_run and not (a.provider and a.model and a.out):
        ap.error('--provider, --model and --out are required')
    {'make': cmd_make, 'run': cmd_run, 'compare': cmd_compare}[a.cmd](a)
