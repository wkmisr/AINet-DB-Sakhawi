"""First calls of a stage through the vendor's Batch API, at half the price (WK 2026-12-29: reading and the judge's relations only).

  batch.prefetch(starts, state_dir, redo=False)
      starts: functions that each make one first call (provider.start(...)). They are run once to collect the request
      bodies, the bodies go out as a batch, and providers.post is replaced by one that hands out the batch's answers.
      The caller then runs as always. What has no answer in the batch (an error, a repair turn) goes to the normal API.
The ids of the batches are kept in state_dir/<vendor>_batches.json (no keys, no text), so that a run that was stopped
picks up the batch already sent instead of paying for it twice. Anthropic and Google only.
"""
import os, json, time, hashlib, urllib.request, urllib.error
import providers

ANTHROPIC = 'https://api.anthropic.com/v1/messages'
GOOGLE = 'https://generativelanguage.googleapis.com/v1beta/'
MAX_BYTES = 15_000_000          # Google takes inline batches below 20 MB
POLL = 60


class Collected(BaseException):
    pass


def http(url, headers, body=None):
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode('utf-8')
    req = urllib.request.Request(url, data=data, headers=dict(headers, **{'content-type': 'application/json'}))
    with urllib.request.urlopen(req, timeout=600) as r:
        return r.read().decode('utf-8')


def norm(body):
    return {k: v for k, v in body.items() if not (k == 'tools' and v in ([], [{'functionDeclarations': []}]))}


def key_of(url, body):
    return hashlib.sha256((url + json.dumps(norm(body), ensure_ascii=False, sort_keys=True)).encode('utf-8')).hexdigest()[:40]


def submit(url, headers, part):
    """part: [(key, body)] -> the id of the batch"""
    if url == ANTHROPIC:
        reqs = []
        for k, b in part:
            b = json.loads(json.dumps(b))
            for m in b['messages']:                      # nobody reads the end of a single message from the cache again
                for c in m['content'] if isinstance(m['content'], list) else []:
                    c.pop('cache_control', None)
            reqs.append({'custom_id': k, 'params': b})
        return json.loads(http(url + '/batches', headers, {'requests': reqs}))['id']
    return json.loads(http(url.replace(':generateContent', ':batchGenerateContent'), headers, {'batch': {
        'display_name': 'ainet-db', 'input_config': {'requests': {'requests': [
            {'request': b, 'metadata': {'key': k}} for k, b in part]}}}}))['name']


def fetch(url, headers, bid):
    """None while the batch is running, else {key: the response as the normal API gives it}"""
    out = {}
    if url == ANTHROPIC:
        if json.loads(http(f'{url}/batches/{bid}', headers))['processing_status'] != 'ended':
            return None
        for line in http(f'{url}/batches/{bid}/results', headers).splitlines():
            r = json.loads(line) if line.strip() else {}
            if (r.get('result') or {}).get('type') == 'succeeded':
                out[r['custom_id']] = r['result']['message']
        return out
    op = json.loads(http(GOOGLE + bid, headers))
    if not op.get('done'):
        return None
    got = (op.get('response') or {}).get('inlinedResponses') or []
    for r in got.get('inlinedResponses') or [] if isinstance(got, dict) else got:
        if r.get('response'):
            out[(r.get('metadata') or {}).get('key')] = r['response']
    return out


def wait(url, headers, bid):
    t0 = said = time.time()
    while True:
        try:
            r = fetch(url, headers, bid)
            if r is not None:
                return r
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code not in (408, 429):
                print(f'  Batch {bid} を読めません（HTTP {e.code}）。残りは通常の API で走らせます。', flush=True)
                return {}
        except OSError:                                  # the network is away for a while: the batch goes on without us
            pass
        if time.time() - said > 600:
            said = time.time(); print(f'  Batch 待ち {int((said - t0) / 60)} 分（長ければ24時間。止めても、同じ命令で続きから）', flush=True)
        time.sleep(POLL)


def prefetch(starts, state_dir, redo=False):
    real, todo = providers.post, {}

    def collect(url, headers, body, tries=4):
        todo[key_of(url, body)] = (url, headers, norm(body)); raise Collected

    providers.post = collect
    try:
        for s in starts:
            try:
                s()
            except Collected:
                pass
    finally:
        providers.post = real
    if not todo:
        return {}
    url, headers, _ = next(iter(todo.values()))
    if url != ANTHROPIC and not url.startswith(GOOGLE):
        raise RuntimeError('batch: only for Anthropic and Google')
    p = os.path.join(state_dir, ('anthropic' if url == ANTHROPIC else 'google') + '_batches.json')
    old = json.load(open(p, encoding='utf-8')) if os.path.exists(p) and not redo else []
    use = [b for b in old if set(b['keys']) & set(todo)]
    sent = {k for b in use for k in b['keys']}
    parts, size = [[]], 0
    for k, (_, _, b) in todo.items():
        if k in sent:
            continue
        n = len(json.dumps(b, ensure_ascii=False).encode('utf-8'))
        if parts[-1] and size + n > MAX_BYTES:
            parts.append([]); size = 0
        parts[-1].append((k, b)); size += n
    for part in filter(None, parts):
        try:
            b = {'id': submit(url, headers, part), 'keys': [k for k, _ in part]}
        except (OSError, KeyError, ValueError) as e:
            why = e.read().decode('utf-8', 'replace')[:300] if isinstance(e, urllib.error.HTTPError) else ''
            print(f'  Batch を送れません（{e} {why}）。この {len(part)} 件は通常の API で走らせます。', flush=True); continue
        old.append(b); use.append(b)
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(old, f)
    print(f'  Batch {len(use)} 個、{len(todo)} 件。答えを待ちます。', flush=True)
    answers = {}
    for b in use:
        answers.update(wait(url, headers, b['id']))
    print(f'  Batch の答え {len(set(answers) & set(todo))}/{len(todo)} 件。', flush=True)

    def post(url, headers, body, tries=4):
        r = answers.pop(key_of(url, body), None)
        if r is None:
            return real(url, headers, body, tries)
        r.setdefault('usageMetadata' if 'candidates' in r else 'usage', {})['batch'] = True      # for the cost: half the price
        return r

    providers.post = post
    return answers
