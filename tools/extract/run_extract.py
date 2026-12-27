#!/usr/bin/env python3
"""Run the extraction (design v5, stage 1) of one or more biographies with one vendor's model.

  run_extract.py --provider anthropic --model MODEL_ID --label S --out runs/S INPUT.json [INPUT.json ...]
  run_extract.py --dry-run INPUT.json        print the system prompt and the user message, call nothing

One call per biography, no tools. The answer is checked (JSON, schema, every quote present in the text, item
numbers, references of relations) and the model is asked once to repair it. OUT/<record>.json keeps the answer,
the problems left, the token counts, the seconds and the provenance. Nothing is written to the records.
Options of the vendor's API go in --options as JSON and are recorded with the result.
"""
import os, sys, re, json, time, argparse, datetime, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'identify', 'trial'))
import providers                      # noqa: E402
from providers import PROVIDERS       # noqa: E402
from locate import locate_items       # noqa: E402

PROMPTS = os.path.join(HERE, 'prompts')
GUIDELINE = 'extraction-trial/0.5'

# also in tools/pipeline/extract_to_mentions.py
FIRST_PERSON = re.compile(r'^[وف]?(?:مني|عني|لي|إلي|الي|علي|عندي|معي|بي|أنا|انا|[\u0621-\u064A]+(?:ت|ته|تها|تهم|تهما|ني|نا))$')
TWENTY = re.compile(r'عشر[يى](?![\u0621-\u064A])')

_post = providers.post


def _post_without_empty_tools(url, headers, body, tries=4):
    """This run has no tools; the three services do not all accept an empty tool list."""
    if body.get('tools') in ([], [{'functionDeclarations': []}]):
        body = {k: v for k, v in body.items() if k != 'tools'}
    return _post(url, headers, body, tries)


providers.post = _post_without_empty_tools


def system_prompt():
    return open(os.path.join(PROMPTS, 'extract.system.md'), encoding='utf-8').read()


def user_message(inp):
    return f"Record: {inp['record']}\n\nText:\n{inp['text']}"


def parse_answer(text):
    t = text.strip()
    m = re.search(r'```(?:json)?\s*(\{.*\})\s*```', t, re.S)
    if m:
        t = m.group(1)
    elif not t.startswith('{'):
        i, j = t.find('{'), t.rfind('}')
        t = t[i:j + 1] if i >= 0 and j > i else t
    return json.loads(t)


def check(answer, inp):
    problems = []
    try:
        import jsonschema
        schema = json.load(open(os.path.join(PROMPTS, 'output.schema.json'), encoding='utf-8'))
        V = getattr(jsonschema, 'Draft202012Validator', None) or jsonschema.Draft7Validator
        for e in V(schema).iter_errors(answer):
            problems.append('schema: ' + '/'.join(str(x) for x in e.absolute_path) + ': ' + e.message[:200])
    except ImportError:
        problems.append('schema: not checked (the jsonschema package is not installed)')
    except Exception as e:                                  # a failing check must not lose the answer
        problems.append(f'schema: not checked ({type(e).__name__}: {e})')
    if not isinstance(answer, dict) or not isinstance(answer.get('items'), list):
        return problems + ['no items list']
    if answer.get('record') != inp['record']:
        problems.append(f"record: expected {inp['record']}, got {answer.get('record')}")
    items = [it for it in answer['items'] if isinstance(it, dict)]
    ns = [it.get('n') for it in items]
    if ns != list(range(1, len(items) + 1)):
        problems.append('items: n must count 1, 2, 3 … in the order of the list')
    _, flags = locate_items(inp['text'], items)
    for it, fl in zip(items, flags):
        if fl == 'not_in_text':
            problems.append(f"item {it.get('n')}: the quote is not in the text word for word: «{str(it.get('quote'))[:80]}»")
    known = set(ns) | {0}
    persons = {it.get('n') for it in items if it.get('kind') == 'person'} | {0}
    works = {it.get('n') for it in items if it.get('kind') == 'work'}
    for r in answer.get('relations') or []:
        if not isinstance(r, dict):
            continue
        a_ok = r.get('a') in persons or (r.get('type') == 'source' and r.get('a') in works)   # a book named as the source
        if not a_ok or r.get('b') not in persons:
            problems.append(f"relation {r.get('a')} {r.get('type')} {r.get('b')}: a and b must be person items (or 0); "
                            "only a `source` may have a work item as a")
        if r.get('a') == r.get('b'):
            problems.append(f"relation {r.get('a')} {r.get('type')} {r.get('b')}: the two sides are the same")
    for it in items:
        if it.get('who') == 'narrator' and not FIRST_PERSON.match(str(it.get('quote')).strip()):
            problems.append(f"item {it.get('n')}: who: narrator only on a word in the first person, not on «{str(it.get('quote'))[:40]}»")
        if 'served' in it and it['served'] not in persons:
            problems.append(f"item {it.get('n')}: served must be the number of a person item")
        if it.get('kind') == 'month' and isinstance(it.get('d'), int) and it['d'] < 20 and TWENTY.search(str(it.get('quote'))):
            problems.append(f"item {it.get('n')}: «{it['quote']}» is a day from 21 on, not {it['d']}")
        if 'by' in it and it['by'] not in persons:
            problems.append(f"item {it.get('n')}: by must be the number of a person item")
        if 'holder' in it:
            hs = it['holder'] if isinstance(it['holder'], list) else [it['holder']]
            if any(not isinstance(h, int) or isinstance(h, bool) or h not in persons for h in hs):
                problems.append(f"item {it.get('n')}: holder must be the number of a person item, or a list of such numbers (0 is the subject)")
        if isinstance(it.get('of'), int) and it['of'] not in known:
            problems.append(f"item {it.get('n')}: of points to no item")
    return problems


def run_one(provider, inp, system):
    t0, usage = time.time(), []
    turn = provider.start(system, user_message(inp), [])
    repaired, model = False, turn.get('model')
    while True:
        usage.append(turn.get('usage', {}))
        try:
            answer = parse_answer(turn['text']); problems = check(answer, inp)
        except (ValueError, json.JSONDecodeError) as e:
            answer, problems = None, [f'not JSON: {e}']
        hard = [p for p in problems if not p.startswith('schema: not checked')]
        if hard and not repaired:
            repaired = True
            turn = provider.nudge('Your answer cannot be used as it stands:\n- ' + '\n- '.join(hard[:20]) +
                                  '\nReturn the complete JSON object again, corrected, and nothing else. '
                                  'Copy each quote from the text exactly.')
            continue
        return answer, problems, usage, model, time.time() - t0, repaired


def commit():
    try:
        return subprocess.run(['git', '-C', HERE, 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
    except OSError:
        return ''


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('inputs', nargs='+'); ap.add_argument('--provider', choices=sorted(PROVIDERS))
    ap.add_argument('--model'); ap.add_argument('--label'); ap.add_argument('--out')
    ap.add_argument('--options', default='{}'); ap.add_argument('--redo', action='store_true')
    ap.add_argument('--dry-run', action='store_true'); ap.add_argument('--workers', type=int, default=1)
    a = ap.parse_args()
    system = system_prompt()
    if a.dry_run:
        print(system); print('=' * 80); print(user_message(json.load(open(a.inputs[0], encoding='utf-8')))); return
    if not (a.provider and a.model and a.out):
        ap.error('--provider, --model and --out are required')
    os.makedirs(a.out, exist_ok=True)
    options, sha = json.loads(a.options), commit()

    def one(path):
        inp = json.load(open(path, encoding='utf-8'))
        dest = os.path.join(a.out, inp['record'] + '.json')
        if os.path.exists(dest) and not a.redo:
            return f"{inp['record']} skipped (result exists)"
        prov = PROVIDERS[a.provider](a.model, dict(options))
        try:
            answer, problems, usage, model, secs, repaired = run_one(prov, inp, system)
            failure = None
        except RuntimeError as e:                       # the service failed: keep the fact, count it in the scoring
            answer, problems, usage, model, secs, repaired, failure = None, [], [], None, 0, False, str(e)
        rec = {'record': inp['record'], 'label': a.label or a.provider, 'answer': answer, 'problems': problems, 'failure': failure,
               'repaired': repaired, 'usage': usage, 'seconds': round(secs, 1), 'chars': len(inp['text']),
               'provenance': {'provider': a.provider, 'model_requested': a.model, 'model_reported': model,
                              'options': {k: v for k, v in options.items() if k != 'script'},
                              'date': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
                              'guideline': GUIDELINE, 'commit': sha, 'input': os.path.basename(path)}}
        json.dump(rec, open(dest, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        n = len((answer or {}).get('items') or [])
        return inp['record'] + ' ' + ('FAILED: ' + failure[:300] if failure else
                                      f"{n} items, {rec['seconds']}s, repaired: {repaired}, problems left: {len(problems)}")

    if a.workers <= 1:
        for path in a.inputs:
            print(one(path), flush=True)
    else:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(a.workers) as ex:
            for line in ex.map(one, a.inputs):
                print(line, flush=True)


if __name__ == '__main__':
    main()
