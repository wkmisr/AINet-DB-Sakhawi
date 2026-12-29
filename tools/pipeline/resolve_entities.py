#!/usr/bin/env python3
"""Let a model decide the places, institutions, offices and works that the word-match left open.

  resolve_entities.py make  --inputs OUT/inputs --entities OUT/entities --out OUT/entities_open
  resolve_entities.py run   --provider anthropic --model MODEL --label E --out OUT/entities_runs/E OUT/entities_open/*.json
  resolve_entities.py merge --entities OUT/entities --run E=OUT/entities_runs/E [--run S=…] --out OUT/entities_final
  resolve_entities.py prompt            print the system prompt (instructions + the authority table)

make   one input per biography that has open items: items that link_entities.py did not link, linked with
       `check`, or left with several candidates. Items linked without `check` are not sent.
run    one call per biography, no tools. The system prompt (prompts/entities.system.md + the active rows of
       authority/entities_registry.tsv: Location, Institution, Office, Text) is the same for every call, so it is
       read from the cache. The answer is checked (every item answered once, IDs in the table and of a category
       that fits the kind) and the model is asked once to repair it.
merge  OUT/entities_final/<record>.json: for every item its final `ref` (or none), where it comes from
       (`by`: dictionary / model label), the model's verdict and note, and `check` wherever a person should look:
       everything a model decided, and every difference between two model runs or between model and dictionary.
       Also final.tsv (all items) and summary.tsv. The first --run is the one whose answers are used.
"""
import os, sys, re, json, csv, time, argparse, datetime, subprocess, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'identify', 'trial'))
sys.path.insert(0, os.path.join(HERE, '..', 'identify'))
import aind_names   # noqa: E402
REGISTRY = os.path.join(HERE, '..', '..', 'authority', 'entities_registry.tsv')
GUIDELINE = 'entities-trial/0.2'
CATS = {'place': ('Location', 'Institution'), 'institution': ('Institution', 'Location'), 'office': ('Office',), 'work': ('Text',)}
ORDER = ('Office', 'Location', 'Institution', 'Text')


def table():
    """({id: category} of the rows shown, the text of the table)."""
    csv.field_size_limit(10 ** 8)
    hide = aind_names.hidden()
    rows = [aind_names.hide_note(r, hide) for r in csv.DictReader(open(REGISTRY, encoding='utf-8'), delimiter='\t')
            if r['status'] == 'active' and r['category'] in ORDER]
    out = []
    for cat in ORDER:
        out.append(f'\n### {cat}\n')
        for r in rows:
            if r['category'] != cat:
                continue
            p = [r['id'], r['label_ar']]
            if r['variants'].strip():
                p.append('= ' + ' ؛ '.join(v.strip() for v in re.split(r'\s*[|;؛]\s*', r['variants']) if v.strip()))
            if r['label_latn'].strip():
                p.append(r['label_latn'].strip())
            if r['class'].strip():
                p.append('[' + r['class'].strip() + ']')
            if r['note'].strip():
                p.append(re.sub(r'\s+', ' ', r['note']).strip()[:120])
            out.append(' | '.join(p))
    return {r['id']: r['category'] for r in rows}, '\n'.join(out)


def system_prompt():
    return open(os.path.join(HERE, 'prompts', 'entities.system.md'), encoding='utf-8').read() + table()[1] + '\n'


def is_open(e):
    return not e.get('ref') or bool(e.get('check'))


def user_message(inp):
    L = [f"Record: {inp['record']}", '', 'Text:', inp['text'], '', 'Items to decide:']
    for it in inp['items']:
        s = f"- n {it['n']} | kind: {it['kind']} | words: «{it['quote']}»"
        if it.get('dictionary'):
            s += f" | dictionary: {it['dictionary']}"
        L.append(s)
    L += ['', 'Return the JSON object described in your instructions.']
    return '\n'.join(L)


def cmd_make(a):
    os.makedirs(a.out, exist_ok=True)
    n_rec = n_items = n_all = 0
    for name in sorted(os.listdir(a.entities)):
        if not name.endswith('.json'):
            continue
        ents = json.load(open(os.path.join(a.entities, name), encoding='utf-8'))
        n_all += len(ents)
        todo = [e for e in ents if is_open(e)]
        if not todo:
            continue
        inp = json.load(open(os.path.join(a.inputs, name), encoding='utf-8'))
        items = []
        for e in todo:
            d = {'n': e['n'], 'kind': e['kind'], 'quote': e['quote']}
            hint = e.get('ref') or ' or '.join(e.get('candidates', []))
            if hint:
                d['dictionary'] = f"{hint}" + (f", place {e['place']}" if e.get('place') else '') + f" ({e.get('how', '')})"
            items.append(d)
        json.dump({'record': inp['record'], 'text': inp['text'], 'items': items},
                  open(os.path.join(a.out, name), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        n_rec += 1; n_items += len(items)
    print(f'{n_items} open items of {n_all} in {n_rec} biographies written to {a.out}')


def parse_answer(text):
    t = text.strip()
    m = re.search(r'```(?:json)?\s*(\{.*\})\s*```', t, re.S)
    if m:
        t = m.group(1)
    elif not t.startswith('{'):
        i, j = t.find('{'), t.rfind('}')
        t = t[i:j + 1] if i >= 0 and j > i else t
    return json.loads(t)


def check(answer, inp, cats):
    if not isinstance(answer, dict) or not isinstance(answer.get('results'), list):
        return ['no results list']
    problems = []
    if answer.get('record') != inp['record']:
        problems.append(f"record: expected {inp['record']}, got {answer.get('record')}")
    kinds = {it['n']: it['kind'] for it in inp['items']}
    seen = collections.Counter(r.get('n') for r in answer['results'] if isinstance(r, dict))
    for n in kinds:
        if seen[n] != 1:
            problems.append(f'item {n}: answered {seen[n]} times, must be once')
    for r in answer['results']:
        if not isinstance(r, dict) or r.get('n') not in kinds:
            problems.append(f"result {r.get('n') if isinstance(r, dict) else r}: no such item"); continue
        n, k, v = r['n'], kinds[r['n']], r.get('verdict')
        if v not in ('id', 'not_in_table', 'not_an_entity'):
            problems.append(f'item {n}: verdict must be id, not_in_table or not_an_entity'); continue
        if v == 'id':
            if r.get('id') not in cats:
                problems.append(f"item {n}: «{r.get('id')}» is not an ID of the table")
            elif cats[r['id']] not in CATS[k]:
                problems.append(f"item {n}: {r['id']} is a row of category {cats[r['id']]}; a {k} needs {' or '.join(CATS[k])}")
            if r.get('certainty') not in ('high', 'medium'):
                problems.append(f'item {n}: certainty must be high or medium')
        elif r.get('id'):
            problems.append(f'item {n}: no id with verdict {v}')
        if r.get('place'):
            if k != 'office' or v != 'id':
                problems.append(f'item {n}: place is only for an office with verdict id')
            elif cats.get(r['place']) not in ('Location', 'Institution'):
                problems.append(f"item {n}: place «{r['place']}» is not a Location or Institution row of the table")
        if (v != 'id' or r.get('certainty') == 'medium') and not str(r.get('note') or '').strip():
            problems.append(f'item {n}: a note is required')
    return problems


def run_one(provider, inp, system, cats):
    t0, usage = time.time(), []
    turn = provider.start(system, user_message(inp), [])
    repaired, model = False, turn.get('model')
    while True:
        usage.append(turn.get('usage', {}))
        try:
            answer = parse_answer(turn['text']); problems = check(answer, inp, cats)
        except (ValueError, json.JSONDecodeError) as e:
            answer, problems = None, [f'not JSON: {e}']
        if problems and not repaired:
            repaired = True
            turn = provider.nudge('Your answer cannot be used as it stands:\n- ' + '\n- '.join(problems[:20]) +
                                  '\nReturn the complete JSON object again, corrected, and nothing else.')
            continue
        return answer, problems, usage, model, time.time() - t0, repaired


def commit():
    try:
        return subprocess.run(['git', '-C', HERE, 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
    except OSError:
        return ''


def cmd_run(a):
    import providers
    post = providers.post

    def post_without_empty_tools(url, headers, body, tries=4):     # the three services do not all accept an empty tool list
        if body.get('tools') in ([], [{'functionDeclarations': []}]):
            body = {k: v for k, v in body.items() if k != 'tools'}
        return post(url, headers, body, tries)
    providers.post = post_without_empty_tools
    cats, _ = table()
    system, options, sha = system_prompt(), json.loads(a.options), commit()
    os.makedirs(a.out, exist_ok=True)

    def one(path):
        inp = json.load(open(path, encoding='utf-8'))
        dest = os.path.join(a.out, inp['record'] + '.json')
        if providers.done(dest) and not a.redo:
            return f"{inp['record']} skipped (result exists)"
        prov = providers.PROVIDERS[a.provider](a.model, dict(options))
        try:
            answer, problems, usage, model, secs, repaired = run_one(prov, inp, system, cats)
            failure = None
        except RuntimeError as e:
            answer, problems, usage, model, secs, repaired, failure = None, [], [], None, 0, False, str(e)
        rec = {'record': inp['record'], 'label': a.label or a.provider, 'answer': answer, 'problems': problems, 'failure': failure,
               'repaired': repaired, 'usage': usage, 'seconds': round(secs, 1),
               'provenance': {'provider': a.provider, 'model_requested': a.model, 'model_reported': model,
                              'options': {k: v for k, v in options.items() if k != 'script'},
                              'date': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
                              'guideline': GUIDELINE, 'commit': sha, 'input': os.path.basename(path)}}
        json.dump(rec, open(dest, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        return inp['record'] + ' ' + ('FAILED: ' + failure[:300] if failure else
                                      f"{len((answer or {}).get('results') or [])} results, {rec['seconds']}s, repaired: {repaired}, problems left: {len(problems)}")

    paths = list(a.inputs)
    if paths:                                   # the first call alone, so that the others read the table from the cache
        print(one(paths[0]), flush=True)
    if a.workers <= 1:
        for path in paths[1:]:
            print(one(path), flush=True)
    else:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(a.workers) as ex:
            for line in ex.map(providers.safely(one), paths[1:]):
                print(line, flush=True)


def load_run(d):
    """{record: {n: result}} of the usable answers; {record: reason} of the others."""
    out, bad = {}, {}
    for name in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if not name.endswith('.json'):
            continue
        r = json.load(open(os.path.join(d, name), encoding='utf-8'))
        if not r.get('answer') or r.get('problems'):
            bad[r['record']] = r.get('failure') or '; '.join(r.get('problems') or []) or 'no answer'
            if not r.get('answer'):
                continue
        out[r['record']] = {x['n']: x for x in r['answer'].get('results') or [] if isinstance(x, dict) and 'n' in x}
    return out, bad


def decision(r):
    return (r.get('verdict'), r.get('id') if r.get('verdict') == 'id' else None, r.get('place') or None) if r else None


def cmd_merge(a):
    runs = []
    for spec in a.run:
        label, _, d = spec.partition('=')
        runs.append((label, *load_run(d)))
    os.makedirs(a.out, exist_ok=True)
    count, rows = collections.Counter(), []
    for name in sorted(os.listdir(a.entities)):
        if not name.endswith('.json'):
            continue
        rid = name[:-5]
        final = []
        for e in json.load(open(os.path.join(a.entities, name), encoding='utf-8')):
            d = {'n': e['n'], 'kind': e['kind'], 'quote': e['quote']}
            if not is_open(e):
                d.update(ref=e['ref'], by='dictionary', how=e['how']); state = 'dictionary'
            else:
                label, res, bad = runs[0]
                r = (res.get(rid) or {}).get(e['n'])
                checks = []
                if r is None:
                    if e.get('ref'):
                        d.update(ref=e['ref'], by='dictionary', how=e['how'])
                        if e.get('place'):
                            d['place'] = e['place']
                    checks.append(f'no usable answer from {label}' + (': ' + bad[rid][:120] if rid in bad else '') + '; ' + e.get('check', 'not linked'))
                    state = 'no_answer'
                else:
                    d.update(by=label, verdict=r['verdict'], note=r.get('note', ''))
                    if r['verdict'] == 'id':
                        d.update(ref=r['id'], certainty=r.get('certainty'))
                        if r.get('place'):
                            d['place'] = r['place']
                    state = 'model_' + r['verdict']
                    checks.append('decided by a model')
                    if e.get('ref') and decision(r)[:2] != ('id', e['ref']):
                        checks.append(f"the dictionary proposed {e['ref']} ({e.get('how', '')})")
                    for l2, res2, _ in runs[1:]:
                        r2 = (res2.get(rid) or {}).get(e['n'])
                        if r2 is not None and decision(r2) != decision(r):
                            checks.append(f"{l2} answered {r2['verdict']} {r2.get('id') or ''} {('place ' + r2['place']) if r2.get('place') else ''}".strip()
                                          + (f": {r2['note'][:160]}" if r2.get('note') else ''))
                            state += '_runs_differ'
                d['check'] = '; '.join(checks)
            count[(e['kind'], state)] += 1
            final.append(d)
            rows.append((rid, d['n'], d['kind'], d['quote'], d.get('ref', ''), d.get('place', ''), d.get('by', ''), d.get('verdict', ''),
                         d.get('certainty', ''), d.get('check', ''), d.get('note', '')))
        json.dump(final, open(os.path.join(a.out, name), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    with open(os.path.join(a.out, 'final.tsv'), 'w', encoding='utf-8') as fh:
        fh.writelines('\t'.join(str(x).replace('\t', ' ').replace('\n', ' ') for x in r) + '\n' for r in rows)
    states = sorted({s for _, s in count})
    with open(os.path.join(a.out, 'summary.tsv'), 'w', encoding='utf-8') as fh:
        fh.write('kind\t' + '\t'.join(states) + '\n'); print('kind\t' + '\t'.join(states))
        for k in CATS:
            line = k + '\t' + '\t'.join(str(count[(k, s)]) for s in states)
            fh.write(line + '\n'); print(line)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    m = sub.add_parser('make'); m.add_argument('--inputs', required=True); m.add_argument('--entities', required=True); m.add_argument('--out', required=True)
    r = sub.add_parser('run'); r.add_argument('inputs', nargs='+'); r.add_argument('--provider', required=True); r.add_argument('--model', required=True)
    r.add_argument('--label'); r.add_argument('--out', required=True); r.add_argument('--options', default='{}')
    r.add_argument('--redo', action='store_true'); r.add_argument('--workers', type=int, default=1)
    g = sub.add_parser('merge'); g.add_argument('--entities', required=True); g.add_argument('--run', action='append', required=True); g.add_argument('--out', required=True)
    sub.add_parser('prompt')
    a = ap.parse_args()
    if a.cmd == 'prompt':
        print(system_prompt())
    else:
        {'make': cmd_make, 'run': cmd_run, 'merge': cmd_merge}[a.cmd](a)


if __name__ == '__main__':
    main()
