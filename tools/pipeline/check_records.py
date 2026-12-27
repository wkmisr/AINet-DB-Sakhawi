#!/usr/bin/env python3
"""Checks on records written by assemble.py.   check_records.py OUT_DIR [--main REPO_ROOT]

For every record: the YAML loads; taking the tags out of the .md gives the text of the input back (when the
batch directory is given with --batch); every tag points to a mention and every mention has one tag; the words
after a tag are the mention's quote; relations, states, events, assessments and sources point to mentions that
exist; every number is a row of the registries of REPO_ROOT (authority/) or a local person of the record.
Prints the counts and exits 1 when anything fails."""
import argparse, csv, glob, json, os, re, sys, collections
import yaml

TAG = re.compile(r'@([A-Z])(\d)(\d+)\[(m\d+)\] ')


def ids_of(root):
    out = set()
    for name in ('persons_registry.tsv', 'entities_registry.tsv'):
        p = os.path.join(root, 'authority', name)
        if os.path.exists(p):
            for r in csv.DictReader(open(p, encoding='utf-8'), delimiter='\t'):
                if r['status'] == 'active':
                    out.add(r['id'])
    return out


def walk(x):
    if isinstance(x, dict):
        for k, v in x.items():
            if k in ('mention', 'active', 'passive', 'assessor', 'by', 'about', 'month_mention') and isinstance(v, str):
                yield k, v
            else:
                yield from walk(v)
    elif isinstance(x, list):
        for v in x:
            yield from walk(v)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--main'); ap.add_argument('--batch'); ap.add_argument('--unlinked', action='store_true')
    a = ap.parse_args()
    known = ids_of(a.main) if a.main else None
    bad, loose, n = [], [], collections.Counter()
    for f in sorted(glob.glob(os.path.join(a.out, 'meta', '*.yml'))):
        rid = os.path.basename(f)[:-4]
        rec = yaml.safe_load(open(f, encoding='utf-8'))
        lines = open(os.path.join(a.out, 'text', rid + '.md'), encoding='utf-8').read().split('\n')
        if lines[0] != f'### $ {rid}':
            bad.append((rid, 'first line of the .md'))
        body = lines[1]
        n['records'] += 1
        if rec.get('entry', {}).get('type') == 'reference':
            n['references'] += 1; continue
        plain = TAG.sub('', body)
        if a.batch:
            src = json.load(open(os.path.join(a.batch, 'inputs', rid + '.json'), encoding='utf-8'))['text']
            if plain != src:
                bad.append((rid, 'text differs from the input'))
        ms = {m['id']: m for m in rec.get('mentions') or []}
        seen = collections.Counter()
        for t in TAG.finditer(body):
            letter, p, w, mid = t.group(1), int(t.group(2)), int(t.group(3)), t.group(4)
            seen[mid] += 1
            if mid not in ms:
                bad.append((rid, f'tag {mid} has no mention')); continue
            words = TAG.sub('', body[t.end():]).split()[:w]
            if words and not re.match(r'^(?:[أوف]?[بلكو]?(?:ال)?|[وف]?لل|[وفبلك]+)$', words[0][:int(t.group(2))]):
                bad.append((rid, f'{mid}: the tag starts inside the word «{words[0]}»'))
            got = ' '.join(words)
            q = ms[mid]['quote']
            if got != q and got[max(p - 9, 0):] != q and not got.endswith(q) and q not in got:
                bad.append((rid, f'{mid}: tag covers «{got}», quote is «{q}»'))
        for m in ms.values():                   # «سابع عشرى» is the 27th, not the 17th
            if m['kind'] == 'month' and re.search(r'عشر[يى](?![\u0621-\u064A])', m['quote']) and (m.get('value') or {}).get('d', 20) < 20:
                bad.append((rid, f"{m['id']}: «{m['quote']}» is a day from 21 on, not {m['value']['d']}"))
        for mid in ms:
            if seen[mid] != 1:
                bad.append((rid, f'{mid}: {seen[mid]} tags'))
            n[ms[mid]['kind']] += 1
        local = {f"{rid}#{p['id']}" for p in rec.get('persons') or []}
        for m in ms.values():
            r = m.get('ref')
            if r:
                n['with a number' if '#' not in r else 'local person'] += 1
                if '#' in r:
                    if r not in local:
                        bad.append((rid, f"{m['id']}: {r} is not a person of the record"))
                elif known is not None and r not in known:
                    bad.append((rid, f"{m['id']}: {r} is not an active row of the registries"))
        used = {v for sec in rec if sec != 'mentions' for _, v in walk(rec[sec])} | {str(x) for s_ in rec.get('states') or [] for x in s_.get('holder') or []}
        told = {x['ref'] for st in rec.get('states') or [] for k in ('places', 'persons', 'orgs', 'holder') for x in st.get(k) or [] if isinstance(x, dict) and x.get('ref')}
        for m in ms.values():                   # a word that is marked but that nothing in the record points to
            if m['kind'] in ('person', 'place', 'institution', 'year', 'work') and m['id'] not in used and not (m.get('ref') and m['ref'] in told):
                n[f"unlinked {m['kind']}"] += 1
                loose.append(f"{rid} {m['id']} {m['kind']} {m['quote']}")
        for sec in ('birth', 'death', 'relations', 'states', 'events', 'assessments', 'sources'):
            for k, v in walk(rec.get(sec)):
                if '#' in v:
                    if v not in local:
                        bad.append((rid, f'{sec}: {k} {v} is not a person of the record'))
                elif v.startswith('AIND-D') or v.startswith('TMP-P-'):    # a person whom no word of the text names
                    if v != rid and known is not None and v not in known:
                        bad.append((rid, f'{sec}: {k} {v} is not an active row of the registries'))
                elif v not in ms:
                    bad.append((rid, f'{sec}: {k} {v} does not exist'))
            if isinstance(rec.get(sec), list):
                n[sec] += len(rec[sec])
            elif rec.get(sec):
                n[sec] += 1
        for s in rec.get('states') or []:
            for h in s.get('holder') or []:
                if not isinstance(h, dict) and h != rid and h not in ms:
                    bad.append((rid, f'states: holder {h} does not exist'))
            for pl in s.get('places') or []:
                if known is not None and pl.get('ref') and pl['ref'] not in known:
                    bad.append((rid, f"states: place {pl['ref']} is not in the registries"))
    for k, v in sorted(n.items()):
        print(f'{v:6d}  {k}')
    if a.unlinked:
        print('\n'.join(loose))
    for rid, why in bad:
        print('FAIL', rid, why)
    print(f'{len(bad)} problems')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
