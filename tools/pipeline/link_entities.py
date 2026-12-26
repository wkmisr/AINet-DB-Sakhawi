#!/usr/bin/env python3
"""Link the places, institutions, offices and works of the extraction to the authority table by their words.

  python3 -I link_entities.py --inputs OUT/inputs --run OUT/extract/H --out OUT/entities

No model. An item is linked only when its words, after a light normalization, are one label or variant of
exactly one active row of authority/entities_registry.tsv in the matching category:
  place -> Location, institution -> Institution (a place or institution may also match the other of the two),
  office -> Office, work -> Text.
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


def load(path=REGISTRY):
    csv.field_size_limit(10 ** 8)
    index = collections.defaultdict(lambda: collections.defaultdict(set))       # category -> form -> ids
    for r in csv.DictReader(open(path, encoding='utf-8'), delimiter='\t'):
        if r['status'] != 'active':
            continue
        for label in [r['label_ar']] + re.split(r'\s*[|;؛]\s*', r.get('variants') or ''):
            if label.strip():
                index[r['category']][norm(label)].add(r['id'])
    return index


def link(item, index):
    for form, how in forms(item['quote']):
        for rank, cat in enumerate(CATS[item['kind']]):
            ids = index[cat].get(form)
            if ids:
                h = how + ('' if rank == 0 else '+other_category')
                return ({'ref': next(iter(ids)), 'how': h} if len(ids) == 1 else {'candidates': sorted(ids), 'how': h + '+ambiguous'})
    return {}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--inputs', required=True); ap.add_argument('--run', required=True); ap.add_argument('--out', required=True)
    a = ap.parse_args()
    index = load()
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
            d = dict(n=it['n'], kind=it['kind'], quote=it['quote'], **link(it, index))
            res.append(d)
            state = 'linked' if d.get('ref') else 'ambiguous' if d.get('candidates') else 'none'
            count[(it['kind'], state)] += 1
            rows.append((run['record'], it['n'], it['kind'], it['quote'], d.get('ref') or '|'.join(d.get('candidates', [])), d.get('how', '')))
        json.dump(res, open(os.path.join(a.out, name), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    with open(os.path.join(a.out, 'links.tsv'), 'w', encoding='utf-8') as fh:
        fh.writelines('\t'.join(map(str, r)) + '\n' for r in rows)
    with open(os.path.join(a.out, 'summary.tsv'), 'w', encoding='utf-8') as fh:
        fh.write('kind\tlinked\tambiguous\tnone\n')
        for k in CATS:
            line = f"{k}\t{count[(k, 'linked')]}\t{count[(k, 'ambiguous')]}\t{count[(k, 'none')]}"
            fh.write(line + '\n'); print(line)


if __name__ == '__main__':
    main()
