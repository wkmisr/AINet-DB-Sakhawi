"""Build the page on which two readers mark, each alone, the words that mean a person (no machine answer is shown).

  python3 build.py CORPUS OUT.html

A first try of three lives, with a Japanese translation beside the text (translations.json, by Claude Opus 5.6;
not reviewed by a person). In all three the review of PR #156 found relations
that the machine had missed. The earlier page, on which the readers also chose the kind of relation, is commit bc4b9d93.
"""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))

IDS = ['AIND-D10145', 'AIND-D10361', 'AIND-D10335']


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
