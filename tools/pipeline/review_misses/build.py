"""Build the page on which two readers list, each alone, the relations of twenty lives (no machine answer is shown).

  python3 build.py CORPUS OUT.html

Ten lives are already processed by the older method (lists/compare10_processed.txt); ten are from the first 100, where the
review of PR #156 found relations that the machine had missed. The order is mixed with a fixed seed.
"""
import json, os, random, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
KNOWN_MISSES = ['D06711', 'D10123', 'D10145', 'D10153', 'D10157', 'D10327', 'D10335', 'D10343', 'D10361', 'D10365']


def main():
    corpus, out = sys.argv[1:3]
    ten = re.findall(r'AIND-D\d+[a-z]?', open(os.path.join(HERE, '..', 'lists', 'compare10_processed.txt'), encoding='utf-8').read())
    ids = list(dict.fromkeys(ten)) + ['AIND-' + x for x in KNOWN_MISSES]
    assert len(ids) == 20, len(ids)
    random.Random(20261227).shuffle(ids)
    text = open(corpus, encoding='utf-8').read()
    lives = []
    for i in ids:
        m = re.search(r'###\$' + i + r' \| \d+\$#(.*?)(?=^###|\Z)', text, re.S | re.M)
        t = re.sub(r'\s+', ' ', m.group(1)).strip()
        t = re.sub(r'^\$+\s*\d*\s*', '', t)                    # the mark and the number of the printed entry
        lives.append({'id': i, 'text': t})
    page = open(os.path.join(HERE, 'index.html'), encoding='utf-8').read()
    data = json.dumps({'set': 'misses1', 'lives': lives}, ensure_ascii=False).replace('<', '\\u003c')
    assert page.count('/*DATA*/null') == 1
    open(out, 'w', encoding='utf-8').write(page.replace('/*DATA*/null', data))
    print(len(lives), 'lives', sum(len(x['text']) for x in lives), 'characters')


if __name__ == '__main__':
    main()
