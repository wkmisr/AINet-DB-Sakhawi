#!/usr/bin/env python3
"""Extraction inputs for a list of biographies, read from the corpus.

  python3 -I make_inputs.py LIST OUTDIR

LIST: a text file with one AIND ID per line (anything after the ID on the line is ignored, so a list of the draft
file names `AIND-D06706_371040729337.xml` works as it is), or a directory whose file names start with AIND IDs.
Writes OUTDIR/inputs/<record>.json = {"record", "text", "mark"} for biographies, the same string that the
identification stage reads (aind_names.Index.read, spaces collapsed), and OUTDIR/references.tsv for the entries
the corpus marks as cross-references ($$$): those are not sent to the extraction.
Prints IDs and lengths only.
"""
import os, sys, re, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'identify'))
import aind_names as A   # noqa: E402

ID = re.compile(r'AIND-D\d{5}[a-z]?')
MARK = re.compile(r'^###\$(AIND-D\d{5}[a-z]?) \| \d{12}\$# (\$+)', re.M)


def read_list(path):
    lines = sorted(os.listdir(path)) if os.path.isdir(path) else open(path, encoding='utf-8').read().splitlines()
    out = []
    for line in lines:
        m = ID.search(line)
        if m and m.group(0) not in out:
            out.append(m.group(0))
    return out


def marks(corpus=A.CORPUS):
    return dict(MARK.findall(open(corpus, encoding='utf-8').read()))


def main(a):
    if len(a) != 2:
        sys.exit(__doc__)
    ids, out = read_list(a[0]), a[1]
    ix, mk = A.Index(), marks()
    os.makedirs(os.path.join(out, 'inputs'), exist_ok=True)
    refs, n, chars = [], 0, 0
    for rid in ids:
        if rid not in ix.pos:
            print(rid, 'NOT IN THE CORPUS'); continue
        text = re.sub(r'\s+', ' ', ix.read(rid)).strip()
        if mk.get(rid) == '$$$':
            refs.append((rid, text)); continue
        json.dump({'record': rid, 'text': text, 'mark': mk.get(rid, '')},
                  open(os.path.join(out, 'inputs', rid + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        n += 1; chars += len(text)
        print(rid, len(text), 'characters')
    with open(os.path.join(out, 'references.tsv'), 'w', encoding='utf-8') as fh:
        for rid, text in refs:
            fh.write(f'{rid}\t{text}\n')
    print(f'{n} biographies ({chars} characters), {len(refs)} cross-references set aside in references.tsv')


if __name__ == '__main__':
    main(sys.argv[1:])
