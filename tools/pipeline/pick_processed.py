"""Choose reviewed lives (made by the old method) to be run through the new method and compared with their records.

  python3 tools/pipeline/pick_processed.py SILVER_IDS > tools/pipeline/lists/compare20_processed.txt
  python3 tools/pipeline/pick_processed.py SILVER_IDS second > tools/pipeline/lists/confirm24_processed.txt

By length, at random with a fixed seed: 10 lives under 400 characters, 10 of 400-1,499. Out: index lines, transfers, lives of
the trials (gold, silver), the ten compared before, and the lives quoted in prompts, guidelines and tests.
"""
import re, glob, os, sys, random
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
L = ROOT + '/tools/pipeline/lists/'
C = open(ROOT + '/0__DawForAIND_renumbered_B54_split20260905.txt', encoding='utf-8').read()
ids = lambda p: {l.split()[0] for l in open(p) if l.startswith('AIND')}
xml = {re.search(r'(AIND-D\d+[a-z]?)_', f).group(1) for f in glob.glob(ROOT + '/Individuals/*/*.xml')}
out = ids(L + 'used_as_examples.txt') | ids(L + 'compare10_processed.txt') | ids(sys.argv[1])
out |= {'AIND-D05781', 'AIND-D10588', 'AIND-D13736', 'AIND-D01906', 'AIND-D02041', 'AIND-D09429', 'AIND-D13694', 'AIND-D00974', 'AIND-D06861', 'AIND-D09431', 'AIND-D08057'}
E = [(m.group(1), int(m.group(2)), re.sub(r'\s+', ' ', m.group(3)).strip()) for m in re.finditer(r'###\$(AIND-D(\d+)[a-z]?) \| \d+\$#(.*?)(?=^###|\Z)', C, re.S | re.M)]
last = max(n for i, n, t in E if n < 11400 and re.match(r'\$ \d+ أبو', t))
P = [(i, len(t)) for i, n, t in E if i in xml and not t.startswith('$$$') and not last < n < 12844]
second = len(sys.argv) > 2                          # the confirming set: other lives, and four long ones
if second:
    out |= ids(L + 'compare20_processed.txt')
rng = random.Random(20261229 if second else 20261228); pick = []
for a, b, k in ((0, 400, 10), (400, 1500, 10)) + (((1500, 10**6, 4),) if second else ()):
    x = sorted(p for p in P if a <= p[1] < b); y = [p for p in x if p[0] not in out]
    s = rng.sample(y, k); pick += s
    print(a, b, 'reviewed', len(x), 'usable', len(y), 'chosen chars', sum(l for _, l in s), file=sys.stderr)
print('\n'.join(sorted(i for i, _ in pick)))
