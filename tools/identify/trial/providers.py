"""One conversation with tools, for each vendor, over plain HTTPS (no SDKs).

Each adapter keeps the vendor's own message history and exposes the same three steps:
    start(system, user, tools)   -> Turn
    answer(results)              -> Turn        results: [(call_id, name, json_text)]
    nudge(text)                  -> Turn        a plain user message (used once, to repair a malformed answer)
Turn: {'calls': [(call_id, name, args)], 'text': str, 'usage': {...}, 'model': str}

The assistant's content is always sent back exactly as it was received, so that reasoning state
(Anthropic thinking blocks, Gemini thought signatures, OpenAI reasoning items) is preserved.

NOT YET RUN AGAINST THE REAL SERVICES (no API keys at the time of writing, 2026-11-29). Request shapes
follow the vendors' documentation as read on that day:
  Anthropic  POST https://api.anthropic.com/v1/messages
  OpenAI     POST https://api.openai.com/v1/responses         (function tools; state kept with previous_response_id)
  Google     POST https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent
Keys are read from ANTHROPIC_API_KEY, OPENAI_API_KEY, GEMINI_API_KEY.
"""
import os, json, time, http.client, urllib.request, urllib.error


def post(url, headers, body, tries=4):
    data = json.dumps(body, ensure_ascii=False).encode('utf-8')
    for n in range(tries):
        req = urllib.request.Request(url, data=data, headers=dict(headers, **{'content-type': 'application/json'}))
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                return json.loads(r.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            msg = e.read().decode('utf-8', 'replace')[:2000]
            if e.code in (429, 500, 502, 503, 529) and n + 1 < tries:
                time.sleep(5 * 2 ** n); continue
            raise RuntimeError(f'HTTP {e.code} from {url.split("?")[0]}: {msg}')
        except (OSError, http.client.HTTPException, ValueError) as e:      # no line, a cut line, half an answer
            if n + 1 < tries:
                time.sleep(5 * 2 ** n); continue
            raise RuntimeError(f'cannot reach {url.split("?")[0]}: {e}')


def safely(one):
    """One life that breaks the program must not take the others with it: it is told and left without a file, so a rerun asks again."""
    def run(x):
        try:
            return one(x)
        except Exception as e:
            return f'{os.path.basename(str(x))} FAILED: {type(e).__name__}: {str(e)[:300]}'
    return run


def done(path):
    """A result is there, and it is not the record of a call that the service refused (no credit left, HTTP 5xx …)."""
    if not os.path.exists(path):
        return False
    with open(path, encoding='utf-8') as f:
        return not str(json.load(f).get('failure') or '').startswith(('HTTP', 'cannot reach'))


def key(name):
    v = os.environ.get(name)
    if not v:
        raise RuntimeError(f'environment variable {name} is not set')
    return v


class Anthropic:
    name = 'anthropic'

    def __init__(self, model, options=None):
        self.model, self.opt, self.messages = model, options or {}, []

    def _send(self):
        # prompt caching: one breakpoint after the system prompt (covers the tools too) and one at the end of the
        # conversation so far, so that each turn reads the earlier turns from the cache instead of paying for them again
        eph = {'type': 'ephemeral'}
        msgs = list(self.messages)
        last = msgs[-1]
        blocks = [{'type': 'text', 'text': last['content']}] if isinstance(last['content'], str) else [dict(b) for b in last['content']]
        blocks[-1]['cache_control'] = eph
        msgs[-1] = {'role': last['role'], 'content': blocks}
        body = {'model': self.model, 'max_tokens': self.opt.get('max_tokens', 16000),
                'system': [{'type': 'text', 'text': self.system, 'cache_control': eph}],
                'tools': self.tools, 'messages': msgs}
        body.update({k: v for k, v in self.opt.items() if k not in ('max_tokens',)})
        r = post('https://api.anthropic.com/v1/messages',
                 {'x-api-key': key('ANTHROPIC_API_KEY'), 'anthropic-version': '2023-06-01'}, body)
        self.messages.append({'role': 'assistant', 'content': r['content']})
        calls = [(b['id'], b['name'], b.get('input') or {}) for b in r['content'] if b['type'] == 'tool_use']
        text = ''.join(b.get('text', '') for b in r['content'] if b['type'] == 'text')
        return {'calls': calls, 'text': text, 'usage': r.get('usage', {}), 'model': r.get('model', self.model)}

    def start(self, system, user, tools):
        self.system = system
        self.tools = [{'name': t['name'], 'description': t['description'], 'input_schema': t['parameters']} for t in tools]
        self.messages = [{'role': 'user', 'content': user}]
        return self._send()

    def answer(self, results):
        self.messages.append({'role': 'user', 'content': [
            {'type': 'tool_result', 'tool_use_id': cid, 'content': out} for cid, _, out in results]})
        return self._send()

    def nudge(self, text):
        self.messages.append({'role': 'user', 'content': text})
        return self._send()


class OpenAI:
    name = 'openai'

    def __init__(self, model, options=None):
        self.model, self.opt, self.prev = model, options or {}, None

    def _send(self, items):
        body = {'model': self.model, 'instructions': self.system, 'tools': self.tools, 'input': items}
        if self.prev:
            body['previous_response_id'] = self.prev
        body.update(self.opt)
        r = post('https://api.openai.com/v1/responses', {'authorization': 'Bearer ' + key('OPENAI_API_KEY')}, body)
        self.prev = r['id']
        calls, text = [], ''
        for it in r.get('output', []):
            if it.get('type') == 'function_call':
                calls.append((it['call_id'], it['name'], json.loads(it.get('arguments') or '{}')))
            elif it.get('type') == 'message':
                text += ''.join(c.get('text', '') for c in it.get('content', []) if c.get('type') == 'output_text')
        return {'calls': calls, 'text': text, 'usage': r.get('usage', {}), 'model': r.get('model', self.model)}

    def start(self, system, user, tools):
        self.system, self.prev = system, None
        self.tools = [{'type': 'function', 'name': t['name'], 'description': t['description'],
                       'parameters': t['parameters']} for t in tools]
        return self._send([{'role': 'user', 'content': user}])

    def answer(self, results):
        return self._send([{'type': 'function_call_output', 'call_id': cid, 'output': out} for cid, _, out in results])

    def nudge(self, text):
        return self._send([{'role': 'user', 'content': text}])


def _gemini_schema(s):
    """Gemini's function declarations take an OpenAPI subset: drop the keywords it does not know."""
    if isinstance(s, dict):
        return {k: _gemini_schema(v) for k, v in s.items() if k not in ('default', 'minimum', 'maximum', 'minItems', 'maxItems')}
    if isinstance(s, list):
        return [_gemini_schema(x) for x in s]
    return s


class Google:
    name = 'google'

    def __init__(self, model, options=None):
        self.model, self.opt, self.contents = model, options or {}, []

    def _send(self):
        body = {'systemInstruction': {'parts': [{'text': self.system}]}, 'contents': self.contents, 'tools': self.tools}
        if self.opt:
            body['generationConfig'] = self.opt
        r = post(f'https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent',
                 {'x-goog-api-key': key('GEMINI_API_KEY')}, body)
        cand = (r.get('candidates') or [{}])[0]
        content = cand.get('content') or {'role': 'model', 'parts': []}
        self.contents.append(content)                    # verbatim: the parts carry the thought signatures
        calls, text = [], ''
        for n, p in enumerate(content.get('parts', [])):
            if 'functionCall' in p:
                fc = p['functionCall']
                calls.append((fc.get('id') or f'{fc["name"]}#{len(self.contents)}.{n}', fc['name'], fc.get('args') or {}))
            elif 'text' in p and not p.get('thought'):
                text += p['text']
        return {'calls': calls, 'text': text, 'usage': r.get('usageMetadata', {}), 'model': r.get('modelVersion', self.model),
                'finish': cand.get('finishReason')}

    def start(self, system, user, tools):
        self.system = system
        self.tools = [{'functionDeclarations': [{'name': t['name'], 'description': t['description'],
                                                 'parameters': _gemini_schema(t['parameters'])} for t in tools]}]
        self.contents = [{'role': 'user', 'parts': [{'text': user}]}]
        return self._send()

    def answer(self, results):
        self.contents.append({'role': 'user', 'parts': [
            {'functionResponse': {'name': name, 'response': {'result': json.loads(out)}}} for _, name, out in results]})
        return self._send()

    def nudge(self, text):
        self.contents.append({'role': 'user', 'parts': [{'text': text}]})
        return self._send()


class Mock:
    """For tests: plays a script. Each step is {'calls': [(name, args)]} or {'text': '...'}."""
    name = 'mock'

    def __init__(self, model, options=None):
        self.script, self.n, self.seen = list((options or {}).get('script', [])), 0, []

    def _next(self):
        step = self.script[min(self.n, len(self.script) - 1)]; self.n += 1
        return {'calls': [(f'c{self.n}.{i}', nm, ar) for i, (nm, ar) in enumerate(step.get('calls', []))],
                'text': step.get('text', ''), 'usage': {'input_tokens': 10, 'output_tokens': 5}, 'model': 'mock-1'}

    def start(self, system, user, tools):
        self.seen.append(('start', system, user)); return self._next()

    def answer(self, results):
        self.seen.append(('answer', results)); return self._next()

    def nudge(self, text):
        self.seen.append(('nudge', text)); return self._next()


PROVIDERS = {c.name: c for c in (Anthropic, OpenAI, Google, Mock)}
