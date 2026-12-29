#!/usr/bin/env python3
"""From the answers of the extraction to the inputs of the identification.

  python3 -I extract_to_mentions.py --inputs OUT/inputs --run OUT/extract/H --out OUT/identify

For each biography: the person items of the extraction become the mentions m<n> (n = the item number), with the
words as they stand in the text (the extraction is checked on a normalized text; here the place is mapped back),
the occurrence among repeats, the part the person plays (from the relations) and the speaker. Then the input of
the identification is built with tools/identify/trial/make_input.py (pre-search and marking included).

Not sent to the identification, listed in OUT/identify/set_aside.tsv with the reason:
  narrator      the author's first person (fixed by the conventions: AIND-D07578)
  not_in_text   the words are not in the text
  not_marked    the words could not be marked (they cross another mention)
Biographies without a usable answer are listed in OUT/identify/no_answer.tsv.
Prints counts only.
"""
import os, sys, json, argparse, re
HERE = os.path.dirname(os.path.abspath(__file__))
for p in ('../identify', '../identify/trial', '../identify/gold', '../extract'):
    sys.path.insert(0, os.path.join(HERE, p))
from align_gold import norm_with_map   # noqa: E402
from locate import locate_items        # noqa: E402

NARRATOR = 'AIND-D07578'
KIN = {'father', 'mother', 'son', 'daughter', 'brother', 'sister', 'grandfather', 'grandmother', 'grandson',
       'paternal_uncle', 'maternal_uncle', 'siblings_child', 'cousin'}


AFTER_KIN = r'(?<!\S)[وف]?(?:والدا?|والدة|أب[وي]|أبا|أخ[وي]|أخا|أخت|شقيق|شقيقة|جد|جدة|سبط|عم|خال|صهر|ولد|حفيد|ابن عم|ابن أخي|ابن أخت) '


def named_after_kin(text, sp):
    """«إبراهيم بن أحمد … والد أحمد الآتي»: the extraction lists the son, and the first «أحمد» of the text is the father.
    An item found right after «بن» is moved to the same word after a word of kinship, when the heading has one."""
    s, e = sp
    if not re.search(r'(?:^| )(?:بن|ابن) $', text[max(0, s - 5):s]):
        return sp
    m = re.search(AFTER_KIN + '(' + re.escape(text[s:e]) + r')(?!\S)(?! بن )', text[:900])
    return (m.start(1), m.end(1)) if m and m.start(1) > s else sp


def raw_spans(text, items):
    """[(start, end) in `text` or None] and the flags of locate_items."""
    _, idx = norm_with_map(text)
    spans, flags = locate_items(text, items)
    out = []
    for it, sp in zip(items, spans):
        sp = None if sp is None else (idx[sp[0]], idx[sp[1] - 1] + 1)
        out.append(named_after_kin(text, sp) if sp and it.get('kind') == 'person' else sp)
    return out, flags


def occurrence(text, start, end):
    """1-based rank of the match at `start` among the non-overlapping matches that make_input.mark counts."""
    q = text[start:end]
    starts = [m.start() for m in re.finditer(re.escape(q), text)]
    return starts.index(start) + 1 if start in starts else None


def roles(n, relations):
    """What the relations say of item n, in words for the identifying model. A kin word stands alone only when
    the kinship is to the subject of the biography, because make_input reads it for the pre-search."""
    out = []
    for r in relations or []:
        a, b, t = r.get('a'), r.get('b'), r.get('type')
        tail = (' (denied by the author)' if r.get('neg') else '') + (' (unsure)' if r.get('unsure') else '') + \
               (f" [{r['how']}]" if r.get('how') else '')
        other = lambda x: 'the subject' if x == 0 else f'm{x}'
        if a == n and b == 0:
            out.append((f'{t} of the subject' if t in KIN else f'{t}-of the subject') + tail)
        elif a == n:
            out.append(f'{t}-of {other(b)}' + tail)
        elif b == n:
            out.append(f'{other(a)} is {t}-of this person' + tail)
    return '; '.join(out)


# The mark «narrator» counts only on a word in the first person. The model has put it on names («الطاووسي», «المقريزي»),
# and a marked item gets the author's number without anyone looking at it.
FIRST_PERSON = re.compile(r'^[وف]?(?:مني|عني|لي|إلي|الي|علي|عندي|معي|بي|أنا|انا|[\u0621-\u064A]+(?:ت|ته|تها|تهم|تهما|ني))$')


def mentions_of(inp, answer):
    text, items = inp['text'], answer.get('items') or []
    spans, flags = raw_spans(text, items)
    ms, aside = [], []
    for it, sp, fl in zip(items, spans, flags):
        if it.get('kind') != 'person':
            continue
        mid = f"m{it['n']}"
        if it.get('who') == 'narrator' and FIRST_PERSON.match(it['quote'].strip()):
            aside.append((mid, 'narrator', NARRATOR)); continue
        if sp is None:
            aside.append((mid, 'not_in_text', '')); continue
        m = {'id': mid, 'quote': text[sp[0]:sp[1]], 'role': roles(it['n'], answer.get('relations')),
             'start': sp[0], 'end': sp[1]}
        occ = occurrence(text, *sp)
        if occ:
            m['occurrence'] = occ
        if it.get('role'):
            m['role'] = '; '.join(x for x in (m['role'], it['role'].replace('_', ' ')) if x)
        if it.get('speaker') == 'quoted':
            m['speaker'] = 'quoted'
        if fl:
            m['flag'] = fl
        ms.append(m)
    return ms, aside


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--inputs', required=True); ap.add_argument('--run', required=True); ap.add_argument('--out', required=True)
    a = ap.parse_args()
    import importlib.util                       # tools/extract has a make_input.py of its own
    spec = importlib.util.spec_from_file_location('identify_make_input', os.path.join(HERE, '..', 'identify', 'trial', 'make_input.py'))
    make_input = importlib.util.module_from_spec(spec); spec.loader.exec_module(make_input)
    from toolbox import Toolbox
    tb = Toolbox()
    os.makedirs(os.path.join(a.out, 'inputs'), exist_ok=True)
    aside_rows, none_rows, n_rec = [], [], 0
    count = {'mentions': 0, 'narrator': 0, 'not_in_text': 0, 'not_marked': 0, 'biographies without persons': 0}
    for name in sorted(os.listdir(a.inputs)):
        if not name.endswith('.json'):
            continue
        inp = json.load(open(os.path.join(a.inputs, name), encoding='utf-8'))
        rid, path = inp['record'], os.path.join(a.run, name)
        run = json.load(open(path, encoding='utf-8')) if os.path.exists(path) else {}
        if not run.get('answer'):
            why = run.get('failure') or '; '.join(map(str, run.get('problems') or [])) or 'no result file'
            none_rows.append((rid, why[:300])); continue
        ms, aside = mentions_of(inp, run['answer'])
        built = make_input.build(tb, rid, ms, inp['text']) if ms else None
        if built:
            for mid in built['not_marked']:
                aside.append((mid, 'not_marked', ''))
            built['mentions'] = [m for m in built['mentions'] if m['id'] not in built['not_marked']]
            for mid in built['not_marked']:
                built['presearch'].pop(mid, None)
            built['not_marked'] = []
        for mid, why, val in aside:
            aside_rows.append((rid, mid, why, val)); count[why] += 1
        if built and built['mentions']:
            json.dump(built, open(os.path.join(a.out, 'inputs', name), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            n_rec += 1; count['mentions'] += len(built['mentions'])
        else:
            count['biographies without persons'] += 1
    for fn, rows in (('set_aside.tsv', aside_rows), ('no_answer.tsv', none_rows)):
        with open(os.path.join(a.out, fn), 'w', encoding='utf-8') as fh:
            fh.writelines('\t'.join(map(str, r)) + '\n' for r in rows)
    print(f'{n_rec} identification inputs; ' + '; '.join(f'{k}: {v}' for k, v in count.items()) +
          f'; biographies without an answer: {len(none_rows)}')


if __name__ == '__main__':
    main()
