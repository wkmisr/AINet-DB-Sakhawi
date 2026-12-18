#!/usr/bin/env python3
"""align_gold.py の mentions.json から、試行の入力用の言及の一覧（伝記ごと）を作る。

python3 -I to_mentions.py mentions.json 本文を取る様式.xlsx OUTDIR [シート…]
- 人物と記入された言及のまとまり1つを、言及1つ（m1, m2…、本文の順）にする。
- 語句：付け手の中でいちばん多く使われた写し方。同数なら WK、なければ短いほう。
- occurrence：その語句が本文の何番目の出現か（本文の位置から数える）。
- 付け手の備考・役割は入れない（答えのヒントになりうるため）。
- 対応表 map.tsv（シート、m 番号、付けた人、各人の語句）を残す。確認用のファイルと採点はこれで言及を結ぶ。
"""
import json, sys, os, re, collections
import openpyxl
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from align_gold import norm, norm_with_map

M = json.load(open(sys.argv[1], encoding='utf-8'))
src = openpyxl.load_workbook(sys.argv[2], data_only=True)
out = sys.argv[3]
sheets = sys.argv[4:] or ['01_D05781', '02_D10588', '03_D13736', '04_D01906', '05_D02041', '06_D09429', '07_D13694', '08_D00974']
os.makedirs(out, exist_ok=True)
mp = open(os.path.join(out, 'map.tsv'), 'w', encoding='utf-8')
mp.write('sheet\trecord\tmention\twho\tquote_wk\tquote_ota\tquote_ito\n')
for sh in sheets:
    s = src[sh]
    hr = next(i for i in range(1, 40) if str(s.cell(i, 2).value or '').strip() == '種類')
    text = ' '.join(str(s.cell(i, 1).value) for i in range(2, hr) if isinstance(s.cell(i, 1).value, str))
    text = re.sub(r'\s+', ' ', text).strip()
    nt, idx = norm_with_map(text)
    gs = [g for g in M if g['sheet'] == sh and any(x['kind'] == '人物' and not x.get('context') for x in g['items'])]
    gs.sort(key=lambda g: g['start'])
    ms = []
    for n, g in enumerate(gs, 1):
        per = [x for x in g['items'] if x['kind'] == '人物' and not x.get('context')]
        cnt = collections.Counter(x['quote'].strip() for x in per)
        top = max(cnt.values())
        cands = [q for q, c in cnt.items() if c == top]
        wkq = [x['quote'].strip() for x in per if x['who'] == 'wk']
        q = next((c for c in cands if c in wkq), None) or min(cands, key=len)
        it = next(x for x in per if x['quote'].strip() == q)
        start = it['span'][0]
        nq = norm(q)
        occ = 1 + sum(1 for m in re.finditer(re.escape(nq), nt) if m.start() < start)
        ms.append({'id': f'm{n}', 'quote': q, 'occurrence': occ})
        by = collections.defaultdict(list)
        for x in per:
            by[x['who']].append(x['quote'].strip())
        mp.write('\t'.join([sh, g['rid'], f'm{n}', '+'.join(sorted(by)), *['／'.join(by.get(w, [])) for w in ('wk', 'ota', 'ito')]]) + '\n')
    json.dump({'record': gs[0]['rid'], 'text': text, 'mentions': ms},
              open(os.path.join(out, gs[0]['rid'] + '.mentions.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(sh, gs[0]['rid'], len(ms), 'mentions')
mp.close()
