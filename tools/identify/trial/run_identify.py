#!/usr/bin/env python3
"""Run the identification of one or more biographies with one vendor's model (design v5, sec. 4 and 7).

  run_identify.py --provider anthropic --model MODEL_ID --label A --out runs/A INPUT.json [INPUT.json ...]
  run_identify.py --dry-run INPUT.json            print the system prompt and the user message, call nothing

INPUT.json comes from make_input.py. For each biography the script writes OUT/<record>.json with the
model's answer, whether it passed the schema, the tool log, token counts, seconds and the provenance
(model as reported by the service, date, guideline, commit). Nothing is written to the records.

--max-calls N (default 8) is the cap on tool calls per mention beyond the pre-search (guideline sec. 6.4);
the script enforces N × (number of mentions) for the biography and tells the model when it is used up.
Options of the vendor's API (thinking, reasoning effort, temperature …) go in --options as JSON, and are
recorded with the result. A biography that already has a result in OUT is skipped unless --redo is given.
"""
import os, sys, re, json, time, argparse, datetime, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from toolbox import Toolbox, TOOLS
from make_input import user_message
import providers
from providers import PROVIDERS

PROMPTS = os.path.join(HERE, '..', 'prompts')
GUIDELINE = 'identification/0.1'


def system_prompt(max_calls):
    s = open(os.path.join(PROMPTS, 'identify.system.md'), encoding='utf-8').read()
    conv = open(os.path.join(PROMPTS, 'conventions.md'), encoding='utf-8').read()
    return s.replace('{{MAX_CALLS}}', str(max_calls)).replace('{{CONVENTIONS}}', conv)


def parse_answer(text):
    t = text.strip()
    m = re.search(r'```(?:json)?\s*(\{.*\})\s*```', t, re.S)
    if m:
        t = m.group(1)
    elif not t.startswith('{'):
        i, j = t.find('{'), t.rfind('}')
        t = t[i:j + 1] if i >= 0 and j > i else t
    return json.loads(t)


def check(answer, inp, seen_ids):
    """Problems with an answer: schema, coverage of the mentions, IDs that no tool returned (guideline 2.5)."""
    problems = []
    try:
        import jsonschema
        schema = json.load(open(os.path.join(PROMPTS, 'output.schema.json'), encoding='utf-8'))
        V = getattr(jsonschema, 'Draft202012Validator', None) or jsonschema.Draft7Validator   # old installations: the schema uses nothing beyond draft 7
        for e in V(schema).iter_errors(answer):
            problems.append('schema: ' + '/'.join(str(x) for x in e.absolute_path) + ': ' + e.message[:200])
    except ImportError:
        problems.append('schema: not checked (the jsonschema package is not installed)')
    except Exception as e:                                  # a failing check must not lose the answer
        problems.append(f'schema: not checked ({type(e).__name__}: {e})')
    if not isinstance(answer, dict) or not isinstance(answer.get('results'), list):
        return problems + ['no results list']
    want = [m['id'] for m in inp['mentions']]
    got = [r.get('mention') for r in answer['results'] if isinstance(r, dict)]
    if got != want:
        problems.append(f'mentions: expected {want}, got {got}')
    if answer.get('record') != inp['record']:
        problems.append(f"record: expected {inp['record']}, got {answer.get('record')}")
    for r in answer['results']:
        if not isinstance(r, dict):
            continue
        ids = [r.get('id'), r.get('registry_id')] + [c.get('id') for c in r.get('candidates') or []] + (r.get('other_entries') or [])
        for x in ids:
            if x and x not in seen_ids:
                problems.append(f"{r.get('mention')}: {x} was not returned by a tool in this run and is not in the conventions")
    return problems


def ids_in(obj, out):
    if isinstance(obj, dict):
        for v in obj.values():
            ids_in(v, out)
    elif isinstance(obj, list):
        for v in obj:
            ids_in(v, out)
    elif isinstance(obj, str):
        out.update(re.findall(r'AIND-D\d{5}[a-z]?|TMP-P-\d{6}|wd:Q\d+', obj))


def run_one(provider, tb, inp, max_calls, system, tools=None):
    tools = TOOLS if tools is None else tools
    allowed = {t['name'] for t in tools}
    budget = max_calls * max(1, len(inp['mentions']))
    seen = set(); ids_in(inp, seen); ids_in(system, seen)
    log, usage, t0 = [], [], time.time()
    turn = provider.start(system, user_message(inp), tools)
    repaired, model = False, turn.get('model')
    while True:
        usage.append(turn.get('usage', {}))
        if turn['calls']:
            results = []
            for cid, name, args in turn['calls']:
                if len(log) >= budget:
                    out = {'error': 'The limit on tool calls for this biography is used up. Answer now as the evidence stands, '
                                    'and set the flag budget_exhausted where required steps are still open.'}
                    log.append({'n': len(log) + 1, 'tool': name, 'args': args, 'refused': True})
                elif name not in allowed:
                    out = {'error': f'The tool {name} is not available in this run.'}
                    log.append({'n': len(log) + 1, 'tool': name, 'args': args, 'refused': True})
                else:
                    out = tb.call(name, args)
                    ids_in(out, seen)
                    log.append({'n': len(log) + 1, 'tool': name, 'args': args, 'result': out})
                results.append((cid, name, json.dumps(out, ensure_ascii=False)))
            if len(log) > budget + 20:
                return None, ['the model kept calling tools after the limit'], log, usage, model, time.time() - t0
            turn = provider.answer(results); continue
        try:
            answer = parse_answer(turn['text']); problems = check(answer, inp, seen)
        except (ValueError, json.JSONDecodeError) as e:
            answer, problems = None, [f'not JSON: {e}']
        hard = [p for p in problems if not p.startswith('schema: not checked')]
        if hard and not repaired:
            repaired = True
            turn = provider.nudge('Your answer cannot be used as it stands:\n- ' + '\n- '.join(hard[:12]) +
                                  '\nReturn the complete JSON object again, corrected, and nothing else.')
            continue
        return answer, problems, log, usage, model, time.time() - t0


def commit():
    try:
        return subprocess.run(['git', '-C', HERE, 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
    except OSError:
        return ''


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('inputs', nargs='+'); ap.add_argument('--provider', choices=sorted(PROVIDERS))
    ap.add_argument('--model'); ap.add_argument('--label', help='name of this run in the scoring (e.g. A)')
    ap.add_argument('--out'); ap.add_argument('--max-calls', type=int, default=8)
    ap.add_argument('--options', default='{}'); ap.add_argument('--redo', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--without', default='', help='tools to switch off, comma-separated (e.g. reverse)')
    ap.add_argument('--workers', type=int, default=1, help='biographies run at the same time')
    a = ap.parse_args()
    system = system_prompt(a.max_calls)
    if a.dry_run:
        print(system); print('=' * 80); print(user_message(json.load(open(a.inputs[0], encoding='utf-8')))); return
    if not (a.provider and a.model and a.out):
        ap.error('--provider, --model and --out are required')
    os.makedirs(a.out, exist_ok=True)
    tb, options = Toolbox(), json.loads(a.options)
    off = {x.strip() for x in a.without.split(',') if x.strip()}
    tools = [t for t in TOOLS if t['name'] not in off]
    if off - {t['name'] for t in TOOLS}:
        ap.error('unknown tool in --without: ' + ', '.join(sorted(off - {t['name'] for t in TOOLS})))
    first = tb.ix.persons[0]['id']                       # build the lazy indexes before any thread starts
    for name, args in (('search_text', {'phrases': ['x']}), ('authority', {'query': 'x'}), ('reverse', {'id': first}),
                       ('read', {'id': first}), ('neighbours', {'id': first})):
        tb.call(name, args)
    tb.ix.out_of_scope_row(first)
    sha = commit()

    def one(path):
        inp = json.load(open(path, encoding='utf-8'))
        dest = os.path.join(a.out, inp['record'] + '.json')
        if os.path.exists(dest) and not a.redo and not str(json.load(open(dest, encoding='utf-8')).get('failure') or '').startswith('HTTP'):   # a call that never went through is tried again
            return f"{inp['record']} skipped (result exists)"
        prov = PROVIDERS[a.provider](a.model, dict(options))
        try:
            answer, problems, log, usage, model, secs = run_one(prov, tb, inp, a.max_calls, system, tools)
            failure = None
        except RuntimeError as e:                       # the service failed: keep the fact, count it in the scoring
            answer, problems, log, usage, model, secs, failure = None, [], [], [], None, 0, str(e)
        rec = {'record': inp['record'], 'label': a.label or a.provider, 'answer': answer, 'problems': problems, 'failure': failure,
               'tool_log': log, 'n_calls': sum(1 for x in log if not x.get('refused')), 'n_refused': sum(1 for x in log if x.get('refused')),
               'usage': usage, 'seconds': round(secs, 1),
               'provenance': {'provider': a.provider, 'model_requested': a.model, 'model_reported': model, 'options': {k: v for k, v in options.items() if k != 'script'},
                              'date': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
                              'guideline': GUIDELINE, 'max_calls': a.max_calls, 'tools_off': sorted(off), 'commit': sha, 'input': os.path.basename(path)}}
        json.dump(rec, open(dest, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        return inp['record'] + ' ' + ('FAILED: ' + failure[:300] if failure else
                                      f"{len(inp['mentions'])} mentions, {rec['n_calls']} calls, {rec['seconds']}s, problems: {len(problems)}")

    if a.workers <= 1:
        for path in a.inputs:
            print(one(path), flush=True)
    else:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(a.workers) as ex:
            for line in ex.map(providers.safely(one), a.inputs):
                print(line, flush=True)

if __name__ == '__main__':
    main()
