#!/usr/bin/env python3
"""Contradictions that show a wrong number or a wrong relation without anyone reading the life.   check_logic.py OUT_DIR [--corpus FILE]

Prints: the subject himself as another person; a pair related both ways (father and son with one number: one of the two is a
namesake); two different fathers or mothers; a person who died before the one he taught, led or accompanied was born.
Death and birth years are read from the entries by rule («مات … سنة سبع وأربعين»; hundreds not written count as 8xx), so a
line is a question, not a verdict. Found in prod_001: AIND-D00168, where the upper model and the verifier gave the son the
grandfather's number."""
import argparse, collections, glob, os, re, sys
import yaml
HERE = os.path.dirname(os.path.abspath(__file__))
UNIT = {'احدي': 1, 'احد': 1, 'اثنتين': 2, 'اثنين': 2, 'اثنتي': 2, 'اثني': 2, 'ثلاث': 3, 'اربع': 4, 'خمس': 5, 'ست': 6, 'سبع': 7, 'ثمان': 8, 'ثماني': 8, 'تسع': 9, 'عشر': 10}
TEN = {'عشرين': 20, 'ثلاثين': 30, 'اربعين': 40, 'خمسين': 50, 'ستين': 60, 'سبعين': 70, 'ثمانين': 80, 'تسعين': 90, 'عشره': 10}
HUND = {'سبعمائه': 700, 'سبعماءه': 700, 'ثمانمائه': 800, 'ثمانماءه': 800, 'تسعمائه': 900, 'تسعماءه': 900}
plain = lambda w: re.sub('[أإآ]', 'ا', w).replace('ى', 'ي').replace('ة', 'ه').strip('.,،')


def year(words):
    n = got = h = last = 0
    for w in map(plain, words[:8]):
        for x in (w, w[1:] if w[:1] in 'و' else w):
            if x in HUND:
                h = HUND[x]; got = 1; break
            if x in ('مائه', 'ماءه') and last in (7, 8, 9):      # «ست وثمان مائة»
                h = last * 100; n -= last; break
            if x in UNIT and x != 'عشر' or x in TEN or x == 'عشر':
                last = UNIT.get(x) or TEN[x]; n += last; got = 1; break
        else:
            break
    return (h or 800) + n if got else None


def years(text):
    d = [m for m in re.finditer(r'(?:^|[ .،])[وف]?(?:مات|ماتت|توفي|توفيت) ', text)]
    b = re.search(r'[وف]?(?:ولد|ولدت) ', text)
    def near(p, stop=130):
        m = re.search(r'سنة ', text[p:p + stop]); return year(text[p + m.end():p + m.end() + 70].split()) if m else None
    born, dead = near(b.start()) if b and b.start() < 700 else None, next((y for y in (near(m.start()) for m in reversed(d)) if y), None)
    if born and dead and born >= dead - 5:              # the hundreds were not written, or another man's year
        born = born - 100 if dead - 100 < born - 5 and born - 100 > 690 else None
    return born, dead


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('out')
    ap.add_argument('--corpus', default=os.path.join(HERE, '..', '..', '0__DawForAIND_renumbered_B54_split20260905.txt')); a = ap.parse_args()
    T, top, cur = {}, {}, None
    for line in open(a.corpus, encoding='utf-8'):
        m = re.match(r'###\$(AIND-D\d+[a-z]?) \|', line)
        if m:
            cur = m.group(1); T[cur] = []; top[cur] = line[m.end():]
        elif cur:
            T[cur].append(re.sub(r'^[#~|$ ]+', '', line.rstrip('\n')))
    Y = {k: years(re.sub(r'\s+', ' ', ' '.join(v))) for k, v in T.items()}
    H = {k: re.sub(r'\s+', ' ', re.sub(r'^[^#]*#\$?', '', top[k], count=1) + ' ' + ' '.join(v)).strip('$# ')[:300] for k, v in T.items()}
    first = lambda w: (re.sub(r'^(?:(?:العلامة|الشيخ|القاضي|الحافظ|الإمام|الأمير) )+', '', w.strip()).split() or [''])[0]
    even = lambda w: {'أبو': 'أبي'}.get(w, re.sub('^ال', '', w.replace('إبرهيم', 'إبراهيم')))
    lines, same = [], collections.defaultdict(lambda: collections.defaultdict(list))
    for f in sorted(glob.glob(os.path.join(a.out, 'meta', '*.yml'))):
        y = yaml.load(open(f, encoding='utf-8'), Loader=yaml.CSafeLoader); i = y['id']; M = {m['id']: m for m in y.get('mentions') or []}
        ref = lambda x: M[x].get('ref') if x in M else x
        q = lambda x: f"{x} «{M[x]['quote']}»" if x in M else 'subject' if x == i else x
        lines += [(i, 'the subject himself', q(m['id'])) for m in M.values() if m.get('ref') == i]
        for m in M.values():                        # one wording, two answers in the batch: a mistake is often among them
            w = re.sub(r'^و(?=ا)', '', m['quote'])
            if m['kind'] == 'person' and len(w) > 4 and not re.search(r'(?:ه|ها|هما|هم|نا|تي)$', w):
                same[w][m['ref'] if '#' not in (m.get('ref') or '#') else 'no number'].append(f"{i[5:]}.{m['id']}")
        t = re.sub(r'\s+', ' ', open(f.replace('/meta/', '/text/').replace('.yml', '.md'), encoding='utf-8').read())
        for x in re.finditer(r' (?:بن|ابن) @P\d+\[(m\d+)\] ', t[:700]):
            if x.group(1) in M and not re.search('(?:أخي|عم|خال|شيخنا)', M[x.group(1)]['quote']):
                lines.append((i, 'a person of the text stands in the genealogy', q(x.group(1)), M[x.group(1)].get('ref')))
        for x in re.finditer(r'\[(m\d+)\] ', t):         # «الآتي», «الماضي» promise an entry of the book
            m = M.get(x.group(1)); rest = re.sub(r'@[A-Z]\d+\[m\d+\] ', '', t[x.end():x.end() + 200]) if m else ''
            if m and m['kind'] == 'person' and '#' in (m.get('ref') or '') and re.match(r'\s?(?:الآتي|الاتي|الماضي)(?:ة|ان|ين)?\b(?! أبوه| أبوهما| ذكره في)', rest[len(m['quote']):]):
                lines.append((i, 'the book has an entry of him («الآتي/الماضي»)', q(m['id']), rest[:70]))
        way, par = {}, collections.defaultdict(dict)
        for r in y.get('relations') or []:
            t, x, z = r['subtype'], r['active'], r['passive']; A, B = ref(x), ref(z)
            if t in ('son', 'daughter'):
                x, z, A, B, t = z, x, B, A, 'father' if t == 'son' else 'parent'
            if A == B:
                lines.append((i, 'a person related to himself', t, q(x), q(z)))
            if t in ('father', 'mother', 'grandfather', 'predecessor') and way.get((t, B, A)) and t != 'predecessor':
                lines.append((i, 'both ways', t, q(x), q(z), A, B))
            way[(t, A, B)] = 1
            if t == 'father' and r.get('trigger') != 'rule' and all((k or '').startswith('AIND-D') and '#' not in k and k in H for k in (A, B)):
                son, dad = H[B], H[A]                    # «father» against the genealogy of the son's own heading
                up = re.split(r' (?:بن|ابن) ', son[:160])[1:2]
                if up and even(first(up[0])) not in [even(w) for w in dad[:160].split()]:
                    lines.append((i, "the son's heading names another father", q(x), A, q(z), B, son[:60]))
            if t in ('father', 'mother'):
                par[(t, B)][A] = q(x)
            if t in ('father', 'teacher', 'patron', 'companion', 'colleague', 'rival', 'spouse') and r.get('polarity') != 'negative':
                (ba, da), (bb, db) = Y.get(A, (None, None)), Y.get(B, (None, None))
                if da and bb and da < bb + (0 if t == 'father' else 1):
                    lines.append((i, f'died {da}, before {bb}', t, q(x), A, q(z), B))
                elif t in ('companion', 'colleague', 'rival', 'spouse') and db and ba and db < ba + 1:
                    lines.append((i, f'born {ba}, after {db}', t, q(x), A, q(z), B))
                elif t in ('father', 'teacher') and ba and bb and ba > bb + (-13 if t == 'father' else 25):
                    lines.append((i, f'born {ba}, the other {bb}', t, q(x), A, q(z), B))
        lines += [(i, 'two of them', *k, *v.values()) for k, v in par.items() if len(v) > 1]
    lines += [('one wording, several answers', w, *(f"{k}: {' '.join(v)}" for k, v in d.items())) for w, d in sorted(same.items()) if len(d) > 1]
    for x in lines:
        print(*x, sep=' | ')
    print(len(lines), 'questions')


if __name__ == '__main__':
    main()
