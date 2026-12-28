#!/usr/bin/env python3
"""The next lives to be made, in the order of the book.

  python3 tools/pipeline/pick_next.py DONE_DIR N > tools/pipeline/lists/prod_001.txt

DONE_DIR: a data_v01 directory (its meta/*.yml are done). Also left out: Individuals/, cross-references ($$$), every list
prod_*.txt written before, and the two lives kept unread for a later measurement. Lives of 3,000 characters or more (284 on
2026-12-29) wait: their answers would be longer than one call allows, and none has been tried yet; they need to be read in parts.
"""
import re, glob, os, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
C = open(ROOT + '/0__DawForAIND_renumbered_B54_split20260905.txt', encoding='utf-8').read()
done = {re.search(r'(AIND-D\d+[a-z]?)_', f).group(1) for f in glob.glob(ROOT + '/Individuals/*/*.xml')} | {os.path.basename(f)[:-4] for f in glob.glob(sys.argv[1] + '/meta/*.yml')}
done |= {'AIND-D06861', 'AIND-D09431'}
for f in glob.glob(ROOT + '/tools/pipeline/lists/prod_*.txt'):
    done |= {l.split()[0] for l in open(f) if l.startswith('AIND')}
out, chars, left, long_ = [], [], 0, []
for m in re.finditer(r'###\$(AIND-D\d+[a-z]?) \| \d+\$# (\$+)(.*?)(?=^###|\Z)', C, re.S | re.M):
    if m[1] in done or m[2] == '$$$':
        continue
    left += 1; n = len(re.sub(r'\s+', ' ', m[3]).strip())
    if n >= 3000:
        long_.append(m[1])
    elif len(out) < int(sys.argv[2]):
        out.append(m[1]); chars.append(n)
print('\n'.join(out))
print(f'{len(out)} lives, {sum(chars)} characters, longest {max(chars)}, over 1,500: {sum(c >= 1500 for c in chars)}; still to make, these included: {left}, of which long: {len(long_)}', file=sys.stderr)
