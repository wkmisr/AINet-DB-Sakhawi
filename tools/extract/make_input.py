#!/usr/bin/env python3
"""Inputs for the extraction trial: the text of each biography sheet of a gold form, and nothing else.

  python3 -I make_input.py FORM.xlsx OUTDIR [--sheets 1-8]

Writes OUTDIR/<record>.json = {"record", "sheet", "text"}. The text is the A column above the header row,
joined as in align_gold.py, so that the scorer places the annotators' quotes and the models' quotes in the
same string. The annotators' rows are not read into the input. Prints record IDs and lengths only.
"""
import os, sys, json, re
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'identify', 'gold'))
from align_gold import read   # noqa: E402


def sheet_no(title):
    m = re.match(r'\s*(\d+)', title)
    return int(m.group(1)) if m else None


def parse_range(s):
    out = set()
    for part in s.split(','):
        a, _, b = part.partition('-')
        out.update(range(int(a), int(b or a) + 1))
    return out


def main(a):
    form, out = a[0], a[1]
    want = parse_range(a[a.index('--sheets') + 1]) if '--sheets' in a else set(range(1, 9))
    os.makedirs(out, exist_ok=True)
    for title, d in sorted(read(form, 'x').items()):
        if sheet_no(title) not in want or not d['text']:
            continue
        text = re.sub(r'\s+', ' ', d['text']).strip()
        json.dump({'record': d['rid'], 'sheet': title, 'text': text},
                  open(os.path.join(out, d['rid'] + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(title, d['rid'], len(text), 'characters')


if __name__ == '__main__':
    main(sys.argv[1:])
