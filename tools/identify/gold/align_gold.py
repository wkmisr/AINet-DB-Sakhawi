#!/usr/bin/env python3
"""金の正解（抽出）の突き合わせ：3人の記入を、本文中の位置で対応づける。

使い方: python3 -I align_gold.py OUTDIR wk=PATH ota=PATH ito=PATH
- 各シート A2 の本文に、引用句（正規化したもの）を当て、備考の「N回目」で何番目の出現かを選ぶ。
- 位置が重なる記入どうしを同じ言及とみなす（種類が違っても位置が重なれば同じ行にまとめ、種類は列に残す）。
- 出力：summary.tsv（伝記ごとの数と一致率）、mentions.tsv（言及ごとの行）、unlocated.tsv（本文に当たらなかった記入）。
本文は標準出力に出さない。
"""
import re, sys, json, itertools, collections
import openpyxl

DIAC = re.compile('[ً-ْٰـ]')   # ḥarakāt, dagger alif, tatwīl


def norm(s):
    s = DIAC.sub('', str(s or ''))
    s = re.sub('[إأآٱ]', 'ا', s).replace('ى', 'ي').replace('ة', 'ه')
    return re.sub(r'\s+', ' ', s).strip()


def norm_with_map(text):
    """正規化した本文と、正規化後の各文字が元の何文字目かの対応。"""
    out, idx = [], []
    prev_space = False
    for i, ch in enumerate(str(text)):
        if DIAC.match(ch):
            continue
        ch = re.sub('[إأآٱ]', 'ا', ch).replace('ى', 'ي').replace('ة', 'ه')
        if ch.isspace():
            if prev_space:
                continue
            ch, prev_space = ' ', True
        else:
            prev_space = False
        out.append(ch); idx.append(i)
    return ''.join(out), idx


def kind_of(v):
    k = re.sub(r'[？?（）()]', '', str(v or '')).strip()
    return k, ('？' in str(v or '') or '?' in str(v or ''))


def occ(memo):
    m = re.search(r'(\d+)\s*回目', str(memo or ''))
    return int(m[1]) if m else 1


def read(path, who):
    wb = openpyxl.load_workbook(path, data_only=True)
    recs = {}
    for ws in wb.worksheets:
        rid = ws.cell(1, 2).value
        if not (isinstance(rid, str) and rid.startswith('AIND-D')):
            continue
        hr = next((i for i in range(1, 40) if str(ws.cell(i, 2).value or '').strip() == '種類'), None)
        if hr is None:
            print('no header', who, ws.title); continue
        hdr = [str(ws.cell(hr, c).value or '') for c in range(1, 12)]
        col = {name: i for i, name in enumerate(hdr)}
        q = col.get('本文の語句（コピー）'); idc = col.get('人物の同定')
        memo = next((i for i, h in enumerate(hdr) if h.startswith('備考')), len(hdr) - 1)
        text = ' '.join(str(ws.cell(i, 1).value or '') for i in range(2, hr) if isinstance(ws.cell(i, 1).value, str))
        rows = []
        for r in ws.iter_rows(min_row=hr + 1, values_only=True):
            r = list(r) + [None] * 12
            if not r[1] or not r[q]:
                continue
            k, unsure = kind_of(r[1])
            rows.append({'who': who, 'row': r[0], 'kind': k, 'unsure': unsure, 'quote': str(r[q]).strip(),
                         'occ': occ(r[memo]), 'explicit_occ': bool(re.search(r'\d+\s*回目', str(r[memo] or ''))), 'memo': str(r[memo] or '').strip(),
                         'ident': str(r[idc]).strip() if idc is not None and r[idc] else ''})
        recs[ws.title] = {'rid': rid, 'text': text, 'rows': rows}
    return recs


def locate(nt, row, used):
    """備考に「N回目」があればその出現。なければ、その付け手がまだ使っていない最初の出現。"""
    nq = norm(row['quote'])
    if not nq:
        return None
    starts = [m.start() for m in re.finditer(re.escape(nq), nt)]
    if not starts:
        return None
    key = (row['who'], nq)
    if row['explicit_occ']:
        k = min(row['occ'], len(starts)) - 1
    else:
        free = [i for i, st in enumerate(starts) if st not in used[key]]
        k = free[0] if free else len(starts) - 1
    used[key].add(starts[k])
    return (starts[k], starts[k] + len(nq), len(starts))


def main(a):
    out = a[0]
    src = dict(x.split('=', 1) for x in a[1:])
    data = {who: read(p, who) for who, p in src.items()}
    whos = list(src)
    sheets = sorted(set().union(*[set(d) for d in data.values()]))
    summary, mentions, unlocated = [], [], []
    for sh in sheets:
        text = next(data[w][sh]['text'] for w in whos if sh in data[w] and data[w][sh]['text'])
        rid = next(data[w][sh]['rid'] for w in whos if sh in data[w])
        nt, _ = norm_with_map(text)
        items = []
        used = collections.defaultdict(set)
        for w in whos:
            for row in data[w].get(sh, {'rows': []})['rows']:
                loc = locate(nt, row, used)
                if loc is None:
                    unlocated.append((sh, w, row['row'], row['kind'], row['quote'], row['memo']))
                    continue
                row['span'] = loc[:2]; row['n_occ'] = loc[2]
                items.append(row)
        # 位置の重なりでまとめる（union-find）
        par = list(range(len(items)))
        def f(i):
            while par[i] != i:
                par[i] = par[par[i]]; i = par[i]
            return i
        for i, j in itertools.combinations(range(len(items)), 2):
            a1, b1 = items[i]['span']; a2, b2 = items[j]['span']
            if (items[i]['who'] != items[j]['who'] and a1 < b2 and a2 < b1
                    and (items[i]['kind'] == '人物') == (items[j]['kind'] == '人物')):
                par[f(i)] = f(j)
        groups = collections.defaultdict(list)
        for i, it in enumerate(items):
            groups[f(i)].append(it)
        for g in groups.values():
            if any(x['kind'] == '人物' for x in g):
                a1 = min(x['span'][0] for x in g); b1 = max(x['span'][1] for x in g)
                for x in items:
                    if x['kind'] != '人物' and x['span'][0] < b1 and a1 < x['span'][1]:
                        x.setdefault('ctx_for', 1)
                        g.append(dict(x, context=True))
        annotated = [w for w in whos if sh in data[w] and data[w][sh]['rows']]
        for g in sorted(groups.values(), key=lambda g: min(x['span'][0] for x in g)):
            mentions.append({'sheet': sh, 'rid': rid, 'start': min(x['span'][0] for x in g),
                             'who': sorted({x['who'] for x in g}), 'annotated': annotated, 'items': g})
        # 人物の言及の一致（人物と記した記入を含むまとまり）
        pg = [g for g in groups.values() if any(x['kind'] == '人物' for x in g)]
        
        line = {'sheet': sh, 'rid': rid, 'annotated': '+'.join(annotated),
                **{f'人物_{w}': sum(1 for x in items if x['who'] == w and x['kind'] == '人物') for w in whos},
                '人物のまとまり': len(pg)}
        for w1, w2 in itertools.combinations(annotated, 2):
            s1 = {id(g) for g in pg if any(x['who'] == w1 and x['kind'] == '人物' for x in g)}
            s2 = {id(g) for g in pg if any(x['who'] == w2 and x['kind'] == '人物' for x in g)}
            both = len(s1 & s2)
            line[f'F1_{w1}-{w2}'] = round(2 * both / (len(s1) + len(s2)), 3) if s1 or s2 else ''
        if len(annotated) == 3:
            line['3人一致'] = sum(1 for g in pg if {x['who'] for x in g if x['kind'] == '人物'} == set(annotated))
        summary.append(line)
    import csv, os
    os.makedirs(out, exist_ok=True)
    keys = sorted({k for l in summary for k in l}, key=lambda k: list(summary[0]).index(k) if k in summary[0] else 99)
    with open(f'{out}/summary.tsv', 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, keys, delimiter='\t'); w.writeheader(); w.writerows(summary)
    with open(f'{out}/unlocated.tsv', 'w', encoding='utf-8') as fh:
        fh.write('sheet\twho\trow\tkind\tquote\tmemo\n')
        for u in unlocated:
            fh.write('\t'.join(str(x).replace('\t', ' ').replace('\n', ' ') for x in u) + '\n')
    with open(f'{out}/mentions.json', 'w', encoding='utf-8') as fh:
        json.dump(mentions, fh, ensure_ascii=False, indent=1, default=str)
    print('sheets', len(sheets), 'groups', len(mentions), 'unlocated', len(unlocated))
    for l in summary:
        print({k: v for k, v in l.items() if k not in ('rid',)})


if __name__ == '__main__':
    main(sys.argv[1:])
