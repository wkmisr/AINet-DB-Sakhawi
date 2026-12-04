"""Reading run results and reducing an answer to a comparable conclusion (design v5, sec. 7.3)."""
import os, json, glob

VERDICTS = ('identified', 'undetermined', 'not_found', 'out_of_scope', 'extraction_error')


def load_run(path):
    """{record: result file as written by run_identify.py}. A baseline directory may hold bare answers
    ({"record", "results": [...]}) for the mentions the current pipeline picked up."""
    out = {}
    for f in sorted(glob.glob(os.path.join(path, 'AIND-D*.json'))):
        d = json.load(open(f, encoding='utf-8'))
        if 'answer' not in d and 'results' in d:
            d = {'record': d['record'], 'answer': d, 'tool_log': [], 'usage': [], 'seconds': 0, 'n_calls': 0}
        out[d['record']] = d
    return out


def conclusions(result):
    """{mention: {'verdict', 'id', 'via_same_as', 'raw'}} with same_as_mention followed to the mention it
    points to. A missing or unusable answer gives no entry; the caller counts that as 'no_answer'."""
    ans = (result or {}).get('answer')
    if not isinstance(ans, dict):
        return {}
    by = {r.get('mention'): r for r in ans.get('results') or [] if isinstance(r, dict)}
    out = {}
    for mid, r in by.items():
        cur, hops = r, 0
        while cur and cur.get('verdict') == 'same_as_mention' and hops < 20:
            cur, hops = by.get(cur.get('same_as')), hops + 1
        if not cur or cur.get('verdict') not in VERDICTS:
            continue
        out[mid] = {'verdict': cur['verdict'], 'id': cur.get('id') if cur['verdict'] == 'identified' else None,
                    'via_same_as': hops > 0, 'raw': r, 'head': cur}
    return out


def key(c):
    return 'no_answer' if c is None else (c['verdict'] + (' ' + c['id'] if c.get('id') else ''))


def parse_runs(specs):
    """['A=runs/A', ...] -> {'A': {record: result}}"""
    return {s.split('=', 1)[0]: load_run(s.split('=', 1)[1]) for s in specs}


def load_inputs(path):
    return {d['record']: d for d in (json.load(open(f, encoding='utf-8')) for f in sorted(glob.glob(os.path.join(path, 'AIND-D*.json'))))}
