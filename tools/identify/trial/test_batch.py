"""batch.py against a stand-in for the two services: no key, no network."""
import os, sys, json, tempfile, urllib.error
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, '..', '..', 'extract')]
os.environ.update(ANTHROPIC_API_KEY='secret-a', GEMINI_API_KEY='secret-g')
import run_extract, providers, batch    # noqa: E402
from providers import PROVIDERS         # noqa: E402

batch.POLL = 0; batch.time.sleep = lambda s: None
sent, polls, normal = [], [0], []


def http(url, headers, body=None):
    if body is not None:
        if DOWN:
            raise urllib.error.URLError('down')
        sent.append((url, body)); return json.dumps({'id': 'b1', 'name': 'batches/1'})
    polls[0] += 1
    if polls[0] == 1:
        raise urllib.error.URLError('the network is away')
    if polls[0] == 2:
        return json.dumps({'processing_status': 'in_progress'})
    if url.endswith('/results'):
        rs = sent[0][1]['requests']
        return '\n'.join([json.dumps({'custom_id': rs[1]['custom_id'], 'result': {'type': 'expired'}}),
                          json.dumps({'custom_id': rs[0]['custom_id'], 'result': {'type': 'succeeded', 'message': {
                              'content': [{'type': 'text', 'text': 'from the batch'}], 'usage': {'output_tokens': 1}}}})])
    if 'google' in url:
        rs = sent[-1][1]['batch']['input_config']['requests']['requests']
        return json.dumps({'done': True, 'response': {'inlinedResponses': {'inlinedResponses': [
            {'metadata': r['metadata'], 'response': {'candidates': [{'content': {'parts': [{'text': 'g'}]}}]}} for r in rs]}}})
    return json.dumps({'processing_status': 'ended'})


def real(url, headers, body, tries=4):
    normal.append(body)
    return {'content': [{'type': 'text', 'text': 'normal'}], 'usage': {}}


batch.http = http; DOWN = False
start = lambda p, u: PROVIDERS[p]('m', {}).start('sys', u, [])
with tempfile.TemporaryDirectory() as d:
    providers.post = real
    batch.prefetch([lambda u=u: start('anthropic', u) for u in ('one', 'two')], d)
    reqs = sent[0][1]['requests']
    assert len(reqs) == 2 and 'tools' not in reqs[0]['params'], 'one batch, no empty tool list'
    assert 'cache_control' not in reqs[0]['params']['messages'][0]['content'][0] and 'cache_control' in reqs[0]['params']['system'][0]
    a = PROVIDERS['anthropic']('m', {}); t = a.start('sys', 'one', [])
    assert t['text'] == 'from the batch' and t['usage']['batch'] is True and not normal
    assert start('anthropic', 'two')['text'] == 'normal', 'an expired request goes to the normal API'
    assert a.nudge('again')['text'] == 'normal' and len(normal) == 2, 'so does a repair turn'
    assert 'secret' not in open(os.path.join(d, 'anthropic_batches.json')).read()
    providers.post = real
    batch.prefetch([lambda: start('anthropic', 'one')], d)
    assert len(sent) == 1 and start('anthropic', 'one')['text'] == 'from the batch', 'a second run picks up the batch already sent'
    providers.post = real
    batch.prefetch([lambda: start('google', 'one')], d)
    t = start('google', 'one'); assert t['text'] == 'g' and t['usage']['batch'] is True
    DOWN = True; providers.post = real
    batch.prefetch([lambda: start('anthropic', 'three')], d)
    assert start('anthropic', 'three')['text'] == 'normal', 'no batch: the normal API'
print('batch: ok')
