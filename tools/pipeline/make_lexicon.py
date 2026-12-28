#!/usr/bin/env python3
"""The words that the reviewed records use for offices, places and institutions, with the IDs given to them.

  python3 -I make_lexicon.py DATA_V01_DIR [COMMIT [LIST_TO_LEAVE_OUT]] > tools/pipeline/lexicon.tsv

Reads DATA_V01_DIR/meta/*.yml (aind-yaml 0.1, built from the reviewed TEI on trial/yaml-markdown) and counts,
for each mention of kind office / place / institution that has an ID, the pair (words, ID). The words are
normalized as in tools/extract/locate.py; both the words as they stand in the text and the form without the
proclitic (`norm`) are counted. Output: kind, form, id, count; first line: a comment with the source.
"""
import os, sys, glob, collections
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'identify', 'gold'))
from align_gold import norm   # noqa: E402
import yaml

KINDS = ('office', 'place', 'institution')


def main(a):
    if not a:
        sys.exit(__doc__)
    L = getattr(yaml, 'CSafeLoader', yaml.SafeLoader)
    count, files = collections.Counter(), sorted(glob.glob(os.path.join(a[0], 'meta', '*.yml')))
    if len(a) > 2:                                      # a blind run: without the lives of the list
        out = {l.split()[0] for l in open(a[2], encoding='utf-8') if l.startswith('AIND-')}
        files = [f for f in files if os.path.basename(f)[:-4] not in out]
    for f in files:
        d = yaml.load(open(f, encoding='utf-8'), Loader=L)
        for m in d.get('mentions') or []:
            if m.get('kind') in KINDS and m.get('ref') and m.get('quote'):
                for form in {norm(m['quote']), norm(m.get('norm') or m['quote'])}:
                    if form:
                        count[(m['kind'], form, m['ref'])] += 1
    print(f"# from {len(files)} reviewed records, data_v01 at {a[1] if len(a) > 1 else '?'}")
    for (k, form, ref), n in sorted(count.items()):
        print(f'{k}\t{form}\t{ref}\t{n}')


if __name__ == '__main__':
    main(sys.argv[1:])
