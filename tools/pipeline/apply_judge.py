#!/usr/bin/env python3
"""The first reader's answers with the third judge's decisions on the relations put in.

  python3 -I apply_judge.py BATCH_DIR [--fixes lists/NAME_fixes.json] [--second K] [--first O] [--out J]

Writes BATCH_DIR/extract/J/<id>.json (assemble.py --label J). The items of the first reader keep their numbers; a person
whom only the second reader or the judge has gets a new number after them and is listed in BATCH_DIR/judge/new_persons.json,
because the identification has not seen him. What is put in: `errors` (corrected or struck), differences where the second
reader is right, `missed`. The fixes file holds what W or WK decided against or beyond the judge:
  {"skip": {"AIND-D00036.M1": "why", "AIND-D00144.r21": …, "AIND-D00045.D4": …},   a decision of the judge not followed
   "delete": {"AIND-D00098.r4": "why"}, "retype": {"AIND-D00114.r20": "other"},
   "how": {"AIND-D00034.M1": "قال في أبياتا"},      the words of the text for a relation the judge added
   "same": {"AIND-D00045.جده": 23}}                                                  words that are a person already listed
A relation the judge was not sure of is marked `unsure` when it is new.
"""
import os, sys, json, glob, argparse, collections, re
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'extract')); sys.path.insert(0, os.path.join(HERE, '..', 'identify', 'gold'))
from compare_readers import FLIP                       # noqa: E402
from extract_to_mentions import raw_spans, FIRST_PERSON   # noqa: E402
from align_gold import norm                            # noqa: E402
load = lambda p: json.load(open(p, encoding='utf-8'))
UNSURE = re.compile(r'不確か|確信|自信がな|迷い')


def told(r, quote):
    """The relation as compare_readers prints it."""
    a, b, t = r['a'], r['b'], r['type']
    if t in FLIP and not (t in ('daughter', 'son') and b == 0):
        a, b, t = b, a, FLIP[t]
    return f'{quote[a]} {t} {quote[b]}'


class Life:
    def __init__(s, rid, inp, a, b, same):
        s.rid, s.text, s.same, s.new, s.log = rid, inp['text'], same, [], []
        s.items, s.b = [dict(i) for i in a['items']], b
        s.rels = {f'r{k}': dict(r) for k, r in enumerate(a.get('relations') or [], 1)}
        s.span = {i['n']: sp for i, sp in zip(s.items, raw_spans(s.text, s.items)[0])}
        s.bspan = {i['n']: sp for i, sp in zip(b['items'], raw_spans(s.text, b['items'])[0])}
        s.quote = {i['n']: i['quote'] for i in s.items}; s.quote[0] = 'subject'
        s.bquote = {i['n']: i['quote'] for i in b['items']}; s.bquote[0] = 'subject'
        s.n = max(s.quote)

    def at(s, sp, words, like=None):
        """The number of the person who stands at this place, else a new item."""
        k = f'{s.rid}.{words}'
        if k in s.same:
            return s.same[k]
        for i in s.items:
            x = s.span.get(i['n'])
            if i['kind'] == 'person' and x and sp and x[0] < sp[1] and sp[0] < x[1]:
                return i['n']
        s.n += 1; it = {'n': s.n, 'kind': 'person', 'quote': s.text[sp[0]:sp[1]] if sp else words, **{k: v for k, v in (like or {}).items() if k in ('who', 'speaker')}}
        if it.get('who') == 'narrator' and not FIRST_PERSON.match(it['quote']):
            del it['who']
        s.span[s.n], s.quote[s.n] = sp, it['quote']
        pos = next((j for j, i in enumerate(s.items) if s.span.get(i['n']) and sp and s.span[i['n']][0] > sp[0]), len(s.items))
        s.items.insert(pos, it); s.new.append(it)
        return s.n

    def words(s, w):
        if w == 'subject':
            return 0
        k = f'{s.rid}.{w}'
        if k in s.same:
            return s.same[k]
        q = norm(w)
        for i in s.items:
            if i['kind'] == 'person' and norm(i['quote']) == q:
                return i['n']
        for i in s.b['items']:
            if i['kind'] == 'person' and norm(i['quote']) == q:
                return s.at(s.bspan[i['n']], w, i)
        for i in s.items:
            if i['kind'] == 'person' and (f' {q} ' in f" {norm(i['quote'])} " or f" {norm(i['quote'])} " in f' {q} '):
                return i['n']
        p = s.text.find(w)
        return s.at((p, p + len(w)) if p >= 0 else None, w)

    def from_second(s, line):
        r = next((r for r in s.b.get('relations') or [] if r['type'] != 'source' and told(r, s.bquote) == line), None)
        if not r:
            s.log.append('NOT FOUND in the second reading: ' + line); return None
        I = {i['n']: i for i in s.b['items']}
        end = lambda n: 0 if n == 0 else s.at(s.bspan[n], I[n]['quote'], I[n])
        return {**{k: v for k, v in r.items() if k in ('how', 'neg', 'unsure', 'claimed')}, 'a': end(r['a']), 'type': r['type'], 'b': end(r['b'])}

    def key_of(s, line):
        return next((k for k, r in s.rels.items() if r['type'] != 'source' and told(r, s.quote) == line), None)

    def add(s, r, why):
        if not r or r['a'] == r['b']:
            return
        if any((x['a'], x['type'], x['b']) == (r['a'], r['type'], r['b']) for x in s.rels.values()):
            return
        if UNSURE.search(why or ''):
            r['unsure'] = True
        s.rels[f'r{max([int(k[1:]) for k in s.rels] or [0]) + 1}'] = r
        s.log.append(f"added: {s.quote[r['a']]} {r['type']} {s.quote[r['b']]}")


def put_in(life, d, fixes):
    a, rid = d['answer'], life.rid
    skip = lambda k: f'{rid}.{k}' in fixes.get('skip', {})
    keys = {life.key_of(x['a']): x for x in d['diff'] if x.get('a')}
    for e in a.get('errors') or []:
        k = e['relation']
        if skip(k) or k not in life.rels:
            continue
        if e['problem'] == 'not_relation':
            life.log.append(f"struck: {told(life.rels[k], life.quote)}"); del life.rels[k]; continue
        old = life.rels[k]; new = {'a': life.words(e['a']), 'type': e['type'], 'b': life.words(e['b'])}
        life.log.append(f"changed: {told(old, life.quote)} -> {e['a']} {e['type']} {e['b']}")
        life.rels[k] = {**{x: old[x] for x in ('how', 'neg') if x in old}, **new}
    touched = {e['relation'] for e in a.get('errors') or []}
    say = {x['n']: x for x in a.get('differences') or []}
    for n, x in enumerate(d['diff'], 1):
        v = say.get(n) or {}
        if v.get('right') != 'second' or skip(f'D{n}'):
            continue
        k = next((k for k, y in keys.items() if y is x and k), None)
        if x.get('a') and k in life.rels and k not in touched:
            life.log.append(f"struck: {x['a']}"); del life.rels[k]
        if x.get('b'):
            life.add(life.from_second(x['b']), v.get('reason_ja'))
    for n, m in enumerate(a.get('missed') or [], 1):
        if not skip(f'M{n}'):
            how = fixes.get('how', {}).get(f'{rid}.M{n}')
            life.add({'a': life.words(m['a']), 'type': m['type'], 'b': life.words(m['b']), **({'how': how} if how else {})}, '' if how else m.get('reason_ja'))
    who = {i['n'] for i in life.items if i.get('who') == 'narrator'}
    for k, r in list(life.rels.items()):            # «صاحبنا فلان» is a title, no relation to the narrator (0.6)
        other = r['b'] if r['a'] in who else r['a'] if r['b'] in who else None
        if r['type'] == 'companion' and other and not r.get('how') and life.span.get(other) and re.search(r'(?:أ?صحابنا|صاحبنا|صديقنا) $', life.text[:life.span[other][0]]):
            life.log.append(f"struck by rule: {told(r, life.quote)}"); del life.rels[k]
    for k in list(life.rels):
        if f'{rid}.{k}' in fixes.get('delete', {}):
            life.log.append(f"struck by rule: {told(life.rels[k], life.quote)}"); del life.rels[k]
        elif f'{rid}.{k}' in fixes.get('retype', {}):
            life.rels[k]['type'] = fixes['retype'][f'{rid}.{k}']


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('batch'); ap.add_argument('--fixes'); ap.add_argument('--first', default='O'); ap.add_argument('--second', default='K'); ap.add_argument('--out', default='J')
    o = ap.parse_args(); fixes = load(o.fixes) if o.fixes else {}
    dest = os.path.join(o.batch, 'extract', o.out); os.makedirs(dest, exist_ok=True)
    new, count = {}, collections.Counter()
    for f in sorted(glob.glob(os.path.join(o.batch, 'extract', o.first, 'AIND-*.json'))):
        run = load(f); rid = os.path.basename(f)[:-5]; j = os.path.join(o.batch, 'judge', 'relations', rid + '.json')
        if run.get('answer') and os.path.exists(j):
            d = load(j); b = load(os.path.join(o.batch, 'extract', o.second, rid + '.json')).get('answer') or {'items': []}
            life = Life(rid, load(os.path.join(o.batch, 'inputs', rid + '.json')), run['answer'], b, fixes.get('same', {}))
            put_in(life, d, fixes)
            run['answer'] = {**run['answer'], 'items': life.items, 'relations': list(life.rels.values())}
            run['provenance']['judge'] = {k: d['provenance'].get(k) for k in ('model_reported', 'date')}
            for line in life.log:
                count[line.split(':')[0]] += 1; print(rid, line)
            for it in life.new:
                if it.get('who') != 'narrator':
                    new[f"{rid}.m{it['n']}"] = {'words': it['quote'], 'relations': [f"{life.quote[r['a']]} {r['type']} {life.quote[r['b']]}" for r in life.rels.values() if it['n'] in (r['a'], r['b'])]}
        else:
            count['no judge or no reading'] += 1; print(rid, 'no judge or no reading')
        json.dump(run, open(os.path.join(dest, rid + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(new, open(os.path.join(o.batch, 'judge', 'new_persons.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(dict(count), 'new persons without identification:', len(new))
    for k, v in new.items():
        print('  NEW', k, v['words'], v['relations'])


if __name__ == '__main__':
    main()
