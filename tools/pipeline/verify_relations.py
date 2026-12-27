#!/usr/bin/env python3
"""A second model reads the extracted relations against the text, so that a person sees only the doubtful ones.

  verify_relations.py run   --claims lists/<name>_relation_claims.json --inputs OUT/inputs --provider openai --model gpt-6.2-sol
                            --out OUT/relations_check/V [--workers 4] [--redo]
  verify_relations.py merge --claims ... --run OUT/relations_check/V --out rows.json [--sample 10]

claims: the rows written by review_relations/build_rows.py (one per relation or source of the assembled records).
merge writes the same rows with `check` (verdict, reason, flags) and `grp`:
  0 a person looks at it: the checker does not agree, or gave no usable answer, or the extraction was unsure, or a
    pattern known to go wrong is present (stacked kin terms, a relation between two people neither of whom is the subject,
    a relation whose words could not be placed in the text)
  1 both agree, drawn for the sample (--sample percent, by the hash of the key, so the draw is the same every time)
  2 both agree, not shown to a person; also the relations a person already decided in the person review (--overrides)
"""
import os, sys, re, json, time, argparse, datetime, subprocess, hashlib, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'identify', 'trial'))
GUIDELINE = 'relations-check/0.1'
VERDICTS = ('agree', 'direction', 'type', 'other_person', 'not_relation', 'unsure')
KIN = r'(?:عم|عمة|خال|خالة|جد|جدة|أخو|أخي|أخا|أخت|ابن|بن|بنت|ابنة|زوج|زوجة|حفيد|سبط|والد|والدة|صهر|ختن|ربيب|قريب)'
OF = r'(?:أبيه|أبوه|أمه|أخيه|أخوه|أخته|جده|جدته|عمه|خاله|ابنه|ولده|ابنته|زوجته|زوجه|والده|والدته|أخي|أخت|عم|خال)'
STACKED = re.compile(r'(?<![\u0621-\u064A])' + KIN + r'\s+' + OF + r'(?![\u0621-\u064A])')


def load_claims(path):
    by = collections.OrderedDict()
    for r in json.load(open(path, encoding='utf-8'))['rows']:
        by.setdefault(r['rid'], []).append(r)
    return by


def side(x):
    if x.get('subject'):
        return 'the subject'
    return '«' + x['quote'] + '»'


def snippet(c):
    t, out, last = c.get('text', ''), '', 0
    for a, b in c.get('marks') or []:
        out += t[last:a] + '⟦' + t[a:b] + '⟧'; last = b
    return out + t[last:]


def user_message(rid, text, rows):
    lines = [f'Biography {rid}:', text, '', 'Claims:']
    for r in rows:
        lines.append(f"- key {r['key']}: {side(r['a'])} is the {r['type']} of {side(r['b'])}."
                     + (f" (how: {r['how']})" if r.get('how') else '') + (' (stated as a denial)' if r.get('neg') else '')
                     + f"\n  snippet: … {snippet(r['ctx'])} …")
    return '\n'.join(lines)


def parse_answer(text):
    t = text.strip()
    m = re.search(r'```(?:json)?\s*(\{.*\})\s*```', t, re.S)
    if m:
        t = m.group(1)
    elif not t.startswith('{'):
        i, j = t.find('{'), t.rfind('}')
        t = t[i:j + 1] if i >= 0 and j > i else t
    return json.loads(t)


def norm(s):
    return re.sub(r'\s+', ' ', s or '').strip()


def check(answer, text, rows):
    problems, seen = [], {}
    if not isinstance(answer, dict) or not isinstance(answer.get('results'), list):
        return ['no "results" list']
    for x in answer['results']:
        if not isinstance(x, dict) or 'key' not in x:
            problems.append('a result without a key'); continue
        seen[x['key']] = x
        if x.get('verdict') not in VERDICTS:
            problems.append(f"{x['key']}: verdict must be one of {', '.join(VERDICTS)}")
        if x.get('verdict') == 'type' and not x.get('type'):
            problems.append(f"{x['key']}: verdict type needs the right type")
        if x.get('evidence') and norm(x['evidence']) not in norm(text):
            problems.append(f"{x['key']}: evidence is not a run of words of the text; copy it exactly")
        if x.get('verdict') not in ('agree', None) and not x.get('reason_ja'):
            problems.append(f"{x['key']}: reason_ja is missing")
    for r in rows:
        if r['key'] not in seen:
            problems.append(f"{r['key']}: no result")
    return problems


def run_one(provider, system, rid, text, rows):
    t0, usage = time.time(), []
    turn = provider.start(system, user_message(rid, text, rows), [])
    repaired, model = False, turn.get('model')
    while True:
        usage.append(turn.get('usage', {}))
        try:
            answer = parse_answer(turn['text']); problems = check(answer, text, rows)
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

    def post_without_empty_tools(url, headers, body, tries=4):
        if body.get('tools') in ([], [{'functionDeclarations': []}]):
            body = {k: v for k, v in body.items() if k != 'tools'}
        return post(url, headers, body, tries)
    providers.post = post_without_empty_tools
    system = open(os.path.join(HERE, 'prompts', 'relations_check.system.md'), encoding='utf-8').read()
    claims, options, sha = load_claims(a.claims), json.loads(a.options), commit()
    os.makedirs(a.out, exist_ok=True)

    def one(rid):
        dest = os.path.join(a.out, rid + '.json')
        if os.path.exists(dest) and not a.redo and json.load(open(dest, encoding='utf-8')).get('answer'):
            return f'{rid} skipped (result exists)'
        src = os.path.join(a.inputs, rid + '.json')
        if not os.path.exists(src):
            return f'{rid} FAILED: no input text at {src}'
        text = json.load(open(src, encoding='utf-8'))['text']
        prov = providers.PROVIDERS[a.provider](a.model, dict(options))
        try:
            answer, problems, usage, model, secs, repaired = run_one(prov, system, rid, text, claims[rid]); failure = None
        except RuntimeError as e:
            answer, problems, usage, model, secs, repaired, failure = None, [], [], None, 0, False, str(e)
        rec = {'record': rid, 'answer': answer, 'problems': problems, 'failure': failure, 'repaired': repaired, 'usage': usage,
               'seconds': round(secs, 1),
               'provenance': {'provider': a.provider, 'model_requested': a.model, 'model_reported': model,
                              'options': {k: v for k, v in options.items() if k != 'script'},
                              'date': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
                              'guideline': GUIDELINE, 'commit': sha, 'claims': os.path.basename(a.claims)}}
        json.dump(rec, open(dest, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        if failure:
            return f'{rid} FAILED: {failure[:300]}'
        c = collections.Counter(x.get('verdict') for x in (answer or {}).get('results') or [])
        return f"{rid} {dict(c)}, {rec['seconds']}s, repaired: {repaired}, problems left: {len(problems)}"

    rids = list(claims)
    if a.workers <= 1:
        for rid in rids:
            print(one(rid), flush=True)
    else:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(a.workers) as ex:
            for line in ex.map(one, rids):
                print(line, flush=True)
    recs = [json.load(open(p, encoding='utf-8')) for p in (os.path.join(a.out, x + '.json') for x in rids) if os.path.exists(p)]
    bad = [x for x in recs if not x.get('answer')]
    if bad or len(recs) < len(rids):
        why = ' '.join(x.get('failure') or 'no usable answer' for x in bad)
        print(f'\n!!! {len(rids) - len(recs) + len(bad)} / {len(rids)} 件が失敗しました。')
        if 'credit_balance_exhausted' in why or 'insufficient_quota' in why:
            print('!!! 原因：API の残高がありません。残高を足してから、同じ命令をもう一度実行してください（済んだ分は飛ばします）。')
        elif why:
            print('!!! ' + why[:300])
        sys.exit(2)


def flags(r):
    f = []
    if not r['a'].get('subject') and not r['b'].get('subject') and r['type'] != 'source':
        f.append('third_party')
    c = r.get('ctx') or {}
    t, marks = c.get('text', ''), c.get('marks') or []
    if marks and r['sec'] == 0:
        lo, hi = max(0, min(m[0] for m in marks) - 25), max(m[1] for m in marks) + 5
        if STACKED.search(t[lo:hi]):
            f.append('stacked_kin')
    if r.get('unsure'):
        f.append('extraction_unsure')
    if not t:
        f.append('no_snippet')
    return f


def cmd_merge(a):
    data = json.load(open(a.claims, encoding='utf-8'))
    res, model = {}, None
    for rid in {r['rid'] for r in data['rows']}:
        p = os.path.join(a.run, rid + '.json')
        if not os.path.exists(p):
            continue
        rec = json.load(open(p, encoding='utf-8'))
        model = model or rec['provenance'].get('model_reported') or rec['provenance'].get('model_requested')
        bad = {x.split(':')[0] for x in rec.get('problems') or []}
        for x in (rec.get('answer') or {}).get('results') or []:
            if isinstance(x, dict) and x.get('key') and x['key'] not in bad:
                res[x['key']] = x
    count = collections.Counter()
    over = json.load(open(a.overrides, encoding='utf-8')) if a.overrides else {}
    prop = json.load(open(a.proposals, encoding='utf-8')) if a.proposals else {}
    for r in data['rows']:
        x, f = res.get(r['key']), flags(r)
        v = x['verdict'] if x else 'missing'
        r['check'] = {'verdict': v, 'flags': f}
        if x:
            for k in ('type', 'evidence', 'reason_ja'):
                if x.get(k):
                    r['check'][k] = x[k]
        human = any(('relations' in o or o.get('flip') or o.get('relation_type')) for o in
                    (over.get(f"{r['rid']}.{x['mention']}") for x in (r['a'], r['b']) if x.get('mention')) if o)
        if human:
            r['check']['flags'] = f + ['decided_by_person']; r['grp'] = 2
        elif v != 'agree' or f:
            r['grp'] = 0
        else:
            h = int(hashlib.sha256(r['key'].encode()).hexdigest(), 16) % 100
            r['grp'] = 1 if h < a.sample else 2
        q = prop.get(r['key'])
        if q:                                   # a proposal read against the text; shown next to the checker's answer
            r['prop'] = {k: q[k] for k in ('decision', 'type', 'flip', 'note') if k in q}
            r['grp'] = 0
            if q.get('changed'):                # the row is not the one the checker saw
                r['check'] = {'verdict': 'changed', 'flags': []}
        count[r['grp']] += 1
    data['meta'].update({'grouped': True, 'checker': model, 'sample_percent': a.sample, 'guideline': GUIDELINE})
    json.dump(data, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False)
    print(f"{len(data['rows'])} rows: a person looks at {count[0]}, sample {count[1]}, both agree {count[2]}")
    print('verdicts:', dict(collections.Counter(r['check']['verdict'] for r in data['rows'])))
    print('flags:', dict(collections.Counter(x for r in data['rows'] for x in r['check']['flags'])))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    r = sub.add_parser('run'); r.add_argument('--claims', required=True); r.add_argument('--inputs', required=True)
    r.add_argument('--provider', required=True); r.add_argument('--model', required=True); r.add_argument('--out', required=True)
    r.add_argument('--options', default='{}'); r.add_argument('--redo', action='store_true'); r.add_argument('--workers', type=int, default=1)
    m = sub.add_parser('merge'); m.add_argument('--claims', required=True); m.add_argument('--run', required=True)
    m.add_argument('--out', required=True); m.add_argument('--sample', type=int, default=10); m.add_argument('--overrides'); m.add_argument('--proposals')
    a = ap.parse_args()
    {'run': cmd_run, 'merge': cmd_merge}[a.cmd](a)


if __name__ == '__main__':
    main()
