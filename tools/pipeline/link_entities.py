#!/usr/bin/env python3
"""Link the places, institutions, offices and works of the extraction to the authority table by their words.

  python3 -I link_entities.py --inputs OUT/inputs --run OUT/extract/H --out OUT/entities

No model. Sources, in this order:
  1. registry  the words are one label or variant of exactly one active row of authority/entities_registry.tsv
               in the matching category: place -> Location, institution -> Institution (a place or institution
               may also match the other of the two), office -> Office, work -> Text.
  2. lexicon   the words are a form that the reviewed records use (tools/pipeline/lexicon.tsv, made by
               make_lexicon.py), and at least 90% of its uses there have one ID, which is still active.
  3. head      offices only: the longest run of leading words that the lexicon or the registry knows gives the
               office («حجوبية حلب» -> حاجب); the words left over are tried as a place. To be checked by a person.
`how` says which source linked the item and with what form; `check` is set where a person should look
(head matches, forms seen once in the lexicon, forms with more than one ID).
Normalization: as tools/extract/locate.py (vowel signs, alif forms, ى/ي, ة/ه), then, step by step and only
while nothing matches: one-letter proclitics (و ف ب ل ك) off the first word, «لل» -> «ال», the article off or on.
Words that match rows with different IDs are left unlinked and listed as ambiguous. No new ID is issued.
Writes OUT/entities/<record>.json = [{"n", "kind", "quote", "ref"?, "how"?, "candidates"?}], links.tsv (all
items) and summary.tsv (counts by kind). Prints the summary.
"""
import os, sys, json, csv, argparse, collections, re
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'identify', 'gold'))
from align_gold import norm   # noqa: E402

REGISTRY = os.path.join(HERE, '..', '..', 'authority', 'entities_registry.tsv')
LEXICON = os.environ.get('AIND_LEXICON') or os.path.join(HERE, 'lexicon.tsv')
LEX_KIND = {'place': ('place', 'institution'), 'institution': ('institution', 'place'), 'office': ('office',), 'work': ()}
CATS = {'place': ('Location', 'Institution'), 'institution': ('Institution', 'Location'), 'office': ('Office',), 'work': ('Text',)}


def forms(q):
    """Normalized forms of the words, nearest first: (form, how)."""
    n = norm(q)
    out = [(n, 'exact')]
    w = n
    if re.match(r'^[وف](?=\S{3})', w):
        w = w[1:]; out.append((w, 'proclitic'))
    if w.startswith('لل'):
        w = 'ال' + w[2:]; out.append((w, 'proclitic'))
    elif re.match(r'^[بلك](?=\S{3})', w):
        w = w[1:]; out.append((w, 'proclitic'))
    out.append((w[2:], 'article') if w.startswith('ال') else ('ال' + w, 'article'))
    seen, res = set(), []
    for f, how in out:
        if f and f not in seen:
            seen.add(f); res.append((f, how))
    return res


def load(path=REGISTRY, lexicon=LEXICON):
    """({category: {form: ids}} from the registry, {kind: {form: Counter(id)}} from the lexicon, active ids)."""
    csv.field_size_limit(10 ** 8)
    index = collections.defaultdict(lambda: collections.defaultdict(set))
    active = set()
    for r in csv.DictReader(open(path, encoding='utf-8'), delimiter='\t'):
        if r['status'] != 'active':
            continue
        active.add(r['id'])
        for label in [r['label_ar']] + re.split(r'\s*[|;؛]\s*', r.get('variants') or ''):
            if label.strip():
                index[r['category']][norm(label)].add(r['id'])
    lex = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    if os.path.exists(lexicon):
        for line in open(lexicon, encoding='utf-8'):
            if line.startswith('#') or not line.strip():
                continue
            kind, form, ref, n = line.rstrip('\n').split('\t')
            if ref in active:
                lex[kind][form][ref] += int(n)
    return index, lex, active


def lookup(kind, words, index, lex):
    """One try on these words: dict(ref | candidates, how, check?) or {}."""
    for form, how in forms(words):
        for rank, cat in enumerate(CATS[kind]):
            ids = index[cat].get(form)
            if ids:
                h = 'registry:' + how + ('' if rank == 0 else '+other_category')
                return {'ref': next(iter(ids)), 'how': h} if len(ids) == 1 else \
                    {'candidates': sorted(ids), 'how': h, 'check': 'more than one row has these words'}
        for lk in LEX_KIND[kind]:
            c = lex[lk].get(form)
            if c:
                (top, n), tot = c.most_common(1)[0], sum(c.values())
                h = f'lexicon:{how} {n}/{tot}'
                if n / tot < 0.9:
                    return {'candidates': [i for i, _ in c.most_common()], 'how': h, 'check': 'the reviewed records give these words more than one ID'}
                d = {'ref': top, 'how': h}
                if tot == 1:
                    d['check'] = 'seen once in the reviewed records'
                return d
    return {}


def link(item, index, lex=None):
    lex = lex if lex is not None else collections.defaultdict(dict)
    d = lookup(item['kind'], item['quote'], index, lex)
    if d.get('ref') == 'gn:352261' and item['kind'] == 'place':       # «مصر» is the town or, beside «الشام» or «اليمن», the region: the sentence decides (WK 2026-12-27)
        d['check'] = 'the town or the region: read the sentence'
    if d.get('ref') and re.fullmatch(r'[وفبل]?(?:ال|ل)?(?:رمله|مقام الابراهيمي|ناب|ينوب|ناءب|استنابه|امره|امرته)', norm(item['quote'])):
        d['check'] = 'these words are more than one thing: read the sentence'      # review of prod_001: D00172, D00299, D00301, D00013
    if d.get('ref') or item['kind'] != 'office':
        return d
    words = norm(item['quote']).split()
    for n in range(len(words) - 1, 0, -1):                       # the head of an office phrase
        h = lookup('office', ' '.join(words[:n]), index, lex)
        if h.get('ref'):
            out = {'ref': h['ref'], 'how': f"head {n}/{len(words)} " + h['how'], 'check': 'office taken from the leading words'}
            rest = lookup('place', ' '.join(words[n:]), index, lex)
            if rest.get('ref'):
                out['place'] = rest['ref']
            return out
    return d


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--inputs', required=True); ap.add_argument('--run', required=True); ap.add_argument('--out', required=True)
    a = ap.parse_args()
    index, lex, _ = load()
    os.makedirs(a.out, exist_ok=True)
    count, rows = collections.Counter(), []
    for name in sorted(os.listdir(a.inputs)):
        path = os.path.join(a.run, name)
        run = json.load(open(path, encoding='utf-8')) if name.endswith('.json') and os.path.exists(path) else {}
        if not run.get('answer'):
            continue
        res = []
        for it in run['answer'].get('items') or []:
            if it.get('kind') not in CATS:
                continue
            d = dict(n=it['n'], kind=it['kind'], quote=it['quote'], **link(it, index, lex))
            res.append(d)
            state = ('linked' if not d.get('check') else 'linked_check') if d.get('ref') else 'ambiguous' if d.get('candidates') else 'none'
            count[(it['kind'], state)] += 1
            rows.append((run['record'], it['n'], it['kind'], it['quote'], d.get('ref') or '|'.join(d.get('candidates', [])),
                         d.get('place', ''), d.get('how', ''), d.get('check', '')))
        json.dump(res, open(os.path.join(a.out, name), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    with open(os.path.join(a.out, 'links.tsv'), 'w', encoding='utf-8') as fh:
        fh.writelines('\t'.join(map(str, r)) + '\n' for r in rows)
    with open(os.path.join(a.out, 'summary.tsv'), 'w', encoding='utf-8') as fh:
        fh.write('kind\tlinked\tlinked_to_check\tambiguous\tnone\n')
        for k in CATS:
            line = f"{k}\t{count[(k, 'linked')]}\t{count[(k, 'linked_check')]}\t{count[(k, 'ambiguous')]}\t{count[(k, 'none')]}"
            fh.write(line + '\n'); print(line)


if __name__ == '__main__':
    main()
