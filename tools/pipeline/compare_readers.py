#!/usr/bin/env python3
"""Where two independent readers differ on the relations of a life. Only these places need a person.

  python3 -I compare_readers.py --inputs OUT/inputs --a OUT/extract/O --b OUT/extract/K [--out FILE.json]

Two relations are the same when both ends stand on overlapping words of the text (or are the subject), and the types agree
after the direction is put in order (son/father, teacher both ways, spouse of a daughter = father-in-law). Sources are left out.
A relation told twice in other words («أبيه» after «والدهما») is one: kin are compared by the person's part, not by the place.
Kinds of difference: only_a, only_b, type (the same pair, another type).
"""
import os, sys, json, argparse, glob
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'extract'))
sys.path.insert(0, os.path.join(HERE, '..', 'identify', 'gold'))
from locate import locate_items   # noqa: E402
from align_gold import norm       # noqa: E402

FLIP = {'son': 'father', 'daughter': 'father', 'siblings_child': 'paternal_uncle', 'son-in-law': 'father-in-law'}
ONE = {'father', 'mother'}                       # a man has one: any two are the same
SAME = [{'companion', 'other', 'friend'}, {'patron', 'mediator'}]
SYM = {'brother', 'sister', 'spouse', 'rival', 'companion', 'friend', 'brother-in-law', 'cousin', 'other'}


def relations(ans, text):
    items = [i for i in ans.get('items') or [] if isinstance(i, dict)]
    spans, _ = locate_items(text, items)
    where = {i['n']: (tuple(s) if s else None, norm(str(i.get('quote')))) for i, s in zip(items, spans)}; where[0] = 'S'
    quote = {i['n']: i.get('quote') for i in items}; quote[0] = 'subject'
    out = []
    for r in ans.get('relations') or []:
        if r.get('type') == 'source':
            continue
        a, b, t = r['a'], r['b'], r['type']
        if t in FLIP and not (t == 'daughter' and b == 0) and not (t == 'son' and b == 0):
            a, b, t = b, a, FLIP[t]
        out.append({'t': t, 'a': where.get(a), 'b': where.get(b), 'q': f"{quote.get(a)} {t} {quote.get(b)}", 'unsure': bool(r.get('unsure'))})
    return out


def meet(x, y):
    if x == 'S' or y == 'S' or not x or not y:
        return x == y
    if x[0] and y[0] and x[0][0] < y[0][1] and y[0][0] < x[0][1]:
        return True
    return x[1] == y[1] or f' {x[1]} ' in f' {y[1]} ' or f' {y[1]} ' in f' {x[1]} '      # the same words elsewhere in the life


def pair(x, y):
    straight = meet(x['a'], y['a']) and meet(x['b'], y['b'])
    cross = meet(x['a'], y['b']) and meet(x['b'], y['a'])
    return straight, cross


def same(x, y):
    if x['t'] in ONE and x['t'] == y['t'] and x['b'] == y['b'] == 'S':
        return True
    st, cr = pair(x, y)
    if x['t'] == y['t']:
        return st or (cr and x['t'] in SYM)
    return (st or cr) and any(x['t'] in g and y['t'] in g for g in SAME)


def compare(ra, rb):
    d = []
    la = [x for x in ra if not any(same(x, y) for y in rb)]; lb = [y for y in rb if not any(same(x, y) for x in ra)]
    for x in list(la):
        y = next((y for y in lb if any(pair(x, y))), None)
        if y:
            d.append({'kind': 'type', 'a': x['q'], 'b': y['q']}); la.remove(x); lb.remove(y)
    return d + [{'kind': 'only_a', 'a': x['q']} for x in la] + [{'kind': 'only_b', 'b': y['q']} for y in lb]


def main():
    ap = argparse.ArgumentParser()
    for k in ('inputs', 'a', 'b'):
        ap.add_argument('--' + k, required=True)
    ap.add_argument('--out'); o = ap.parse_args()
    res, n = {}, 0
    for f in sorted(glob.glob(os.path.join(o.inputs, '*.json'))):
        inp = json.load(open(f, encoding='utf-8')); rid = inp['record']; r = []
        for d in (o.a, o.b):
            p = os.path.join(d, rid + '.json')
            r.append(relations(json.load(open(p, encoding='utf-8')).get('answer') or {}, inp['text']) if os.path.exists(p) else None)
        if None in r:
            print(rid, 'an answer is missing'); continue
        n += len(r[0]); res[rid] = compare(*r)
        for x in res[rid]:
            print(rid, x['kind'], '|', x.get('a', ''), '|', x.get('b', ''))
    k = sum(map(len, res.values()))
    print(f"{len(res)} lives, {n} relations of the first reader, {k} differences, {sum(1 for v in res.values() if v)} lives with a difference")
    if o.out:
        json.dump(res, open(o.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
