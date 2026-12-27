"""Build the page on which two readers mark, each alone, the words that mean a person (no machine answer is shown).

  python3 build.py CORPUS OUT.html

Twenty lives, with a Japanese translation beside the text (translations.json, by Claude Opus 5.6;
not reviewed by a person). Ten are from the first 100, where the review of PR #156 found
relations that the machine had missed; ten are already processed by the older method (lists/compare10_processed.txt).
The three on top come first, the others are mixed with a fixed seed. The earlier page, on which the readers also chose the kind of relation, is commit bc4b9d93.
"""
import json, os, random, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))

TRY = ['D10145', 'D10361', 'D10335']                                                   # the first three
KNOWN_MISSES = ['D06711', 'D10123', 'D10153', 'D10157', 'D10327', 'D10343', 'D10365']
REST = ['D03285', 'D04259', 'D04285', 'D06143', 'D06453', 'D06461', 'D07068', 'D08071', 'D10011', 'D12848'] + KNOWN_MISSES
random.Random(20261227).shuffle(REST)
IDS = ['AIND-' + i for i in TRY + REST]


def main():
    corpus, out = sys.argv[1:3]
    text = open(corpus, encoding='utf-8').read()
    ja = json.load(open(os.path.join(HERE, 'translations.json'), encoding='utf-8'))
    lives = []
    for i in IDS:
        m = re.search(r'###\$' + i + r' \| \d+\$#(.*?)(?=^###|\Z)', text, re.S | re.M)
        t = re.sub(r'^\$+\s*\d*\s*', '', re.sub(r'\s+', ' ', m.group(1)).strip())      # without the mark and number of the entry
        lives.append({'id': i, 'text': t, 'ja': ja[i]})
    page = open(os.path.join(HERE, 'index.html'), encoding='utf-8').read()
    data = json.dumps({'set': 'persons1', 'lives': lives}, ensure_ascii=False).replace('<', '\\u003c')
    assert page.count('/*DATA*/null') == 1
    open(out, 'w', encoding='utf-8').write(page.replace('/*DATA*/null', data))
    print(len(lives), 'lives', sum(len(x['text'].split()) for x in lives), 'words')


if __name__ == '__main__':
    main()
