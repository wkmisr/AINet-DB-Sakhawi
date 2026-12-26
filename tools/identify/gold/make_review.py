#!/usr/bin/env python3
"""金の試行の結果から、WK の確認用ファイル（モデル名を伏せる）を作る。

python3 make_review.py --inputs INPUTS --gold GOLD_DIR --corpus CORPUS.txt --out REVIEW.xlsx --key KEY.json [--seed 65]
- 言及ごとに、低位2つ（H・L）、上の段（S・F、割れた言及だけ）、検証役（verify/*/runs/V の選択、V_renew）の答えを集め、
  同じ答え（判定と番号）をまとめて A・B・C…の記号で並べる。並びは言及ごとに乱数で決める。
- どの記号がどのモデルの答えかは KEY.json にだけ書く（WK には渡さない）。
- 「一致」：答えが1種類だけ。「割れ」：2種類以上。「全員保留」：1種類で、それが保留。
- 各答えに、相手の伝記の見出し（コーパスから）、確度、決め手の語句（2つまで）、モデルの説明を添える。
"""
import os, sys, re, json, glob, random, argparse, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'trial'))
from results import load_inputs, load_run, conclusions
import openpyxl
from openpyxl.styles import PatternFill, Alignment, Font
from openpyxl.worksheet.datavalidation import DataValidation

VJ = {'identified': '同定', 'not_found': '見つからない', 'out_of_scope': '対象外', 'extraction_error': '抽出の誤り',
      'undetermined': '保留', 'same_as_mention': '伝記内の既出と同一', 'cannot_decide': '決められない（検証役）'}
GJ = {'subject': '被伝者本人', 'not_a_person': '人物でない', 'span': '範囲の誤り'}


def headings(corpus):
    out = {}
    for m in re.finditer(r'###\$+(AIND-D\d+[a-z]?)([^\n]*)\n([^\n]*)', open(corpus, encoding='utf-8').read()):
        head = re.sub(r'[#$|]|\d+', ' ', m[2] + ' ' + m[3])
        out[m[1]] = re.sub(r'\s+', ' ', head).strip()[:80]
    return out


def describe(r, head, H):
    """one answer → (key for grouping, text for the cell)"""
    v = head.get('verdict') if head else r.get('verdict')
    i = head.get('id') if head else r.get('id')
    key = (v, i or '')
    lines = []
    if r.get('verdict') == 'same_as_mention':
        lines.append(f"伝記内の既出 {r.get('same_as')} と同一")
    t = VJ.get(v, v)
    if v == 'identified' and i:
        t += f' {i}' + (f'（{H[i]}）' if i in H else '')
    if v == 'extraction_error' and r.get('ground'):
        t += f"（{GJ.get(r['ground'], r['ground'])}）"
    if r.get('certainty'):
        t += f"　確度 {r['certainty']}"
    lines.append(t)
    if v == 'undetermined' and r.get('candidates'):
        lines.append('候補：' + '、'.join(str(c.get('id') if isinstance(c, dict) else c) for c in r['candidates'][:4]))
    ev = [e.get('quote', '') for e in (r.get('evidence') or []) if isinstance(e, dict)][:2]
    if ev:
        lines.append('決め手：' + ' ／ '.join(ev))
    if r.get('note'):
        lines.append('説明：' + r['note'][:400])
    return key, '\n'.join(lines)


def main():
    ap = argparse.ArgumentParser()
    for k in ('inputs', 'gold', 'corpus', 'out', 'key'):
        ap.add_argument('--' + k, required=True)
    ap.add_argument('--seed', type=int, default=65)
    a = ap.parse_args()
    rnd = random.Random(a.seed)
    H = headings(a.corpus)
    inputs = load_inputs(a.inputs)
    srcs = {k: load_run(os.path.join(a.gold, 'runs', k)) for k in ('H', 'L', 'S', 'F')}
    raw = {k: {rid: {r['mention']: r for r in (d.get('answer') or {}).get('results', [])} for rid, d in run.items()} for k, run in srcs.items()}
    vchoice = collections.defaultdict(dict)     # (rid, mid) -> {src: (key, text)}
    for X in ('HL_S', 'HL_F'):
        for f in glob.glob(os.path.join(a.gold, 'verify', X, 'runs', 'V', '*.json')):
            d = json.load(open(f, encoding='utf-8')); ans = d.get('answer') or {}
            c = ans.get('choice')
            r = dict(ans, verdict='identified' if str(c).startswith(('AIND', 'TMP')) else 'cannot_decide', id=c if str(c).startswith(('AIND', 'TMP')) else None)
            vchoice[(d['record'], d['mention'])][f'V_{X}'] = describe(r, None, H)
        rr = load_run(os.path.join(a.gold, 'verify', X, 'runs', 'V_renew'))
        for rid, d in rr.items():
            cx = conclusions(d)
            for r in (d.get('answer') or {}).get('results', []):
                vchoice[(rid, r['mention'])][f'R_{X}'] = describe(r, cx.get(r['mention']), H)

    wb = openpyxl.Workbook(); ex = wb.active; ex.title = '説明'
    for line in [
        '金の試行：モデルの答えの確認（8伝記・74言及）　2026-12-17',
        '言及ごとに、モデルの答えを A・B・C…の記号で並べた（どのモデルの答えかは伏せてある。並びは言及ごとにばらばら）。',
        '「一致」：答えが1種類だけ。「割れ」：2種類以上。「全員保留」：どの答えも保留。一致の行はさっと、割れと全員保留の行はじっくり。',
        '各答え：判定（同定なら番号と相手の伝記の見出し）、確度、決め手の語句、モデルの説明（英語）。',
        '黄色の欄に記入：',
        '　判定＝正しい答えの記号（A など）。どれも違えば「他」として、正しい番号か判定（見つからない・対象外・抽出の誤り・保留など）を「他の答え」欄に。',
        '　確かめ方＝「根拠」「調べた」「保留」のどれかを文字で（根拠を見て採った／自分で調べて決めた／保留）',
        '　メモ＝迷った点など（任意）。',
        '各シートの上の「開始」「終了」に時刻を入れてください（1言及あたりの所要時間を測るため）。',
        '1〜3件目は、先に独立に付けた答え（12-17 受領）と後で照らします。このファイルでは改めて判定してください。',
        'AI を使わずに記入する。',
    ]:
        ex.append([line])
    ex.column_dimensions['A'].width = 120
    body = wb.create_sheet('本文'); body.append(['シート', '本文']); body.column_dimensions['A'].width = 12; body.column_dimensions['B'].width = 110
    YEL = PatternFill('solid', fgColor='FFF2CC'); GRN = PatternFill('solid', fgColor='E2EFDA'); RED = PatternFill('solid', fgColor='FCE4D6')
    WRAP = Alignment(wrap_text=True, vertical='top')
    dv = DataValidation(type='list', formula1='"根拠を見て採った,自分で調べて決めた,保留"', allow_blank=True)
    key = {}
    order = ['AIND-D05781', 'AIND-D10588', 'AIND-D13736', 'AIND-D01906', 'AIND-D02041', 'AIND-D09429', 'AIND-D13694', 'AIND-D00974']
    stats = collections.Counter()
    for n, rid in enumerate(order, 1):
        inp = inputs[rid]
        ws = wb.create_sheet(f'{n:02d}_{rid[5:]}')
        ws.append(['ID', rid, '開始', '', '終了', ''])
        for c in ('D1', 'F1'):
            ws[c].fill = YEL
        ws.append(['本文はシート「本文」に'])
        body.append([ws.title, re.sub(r'⟦/?m\d+⟧', '', inp['text'])])
        body.row_dimensions[body.max_row].height = min(409, 15 * (len(inp['text']) // 90 + 2))
        body.cell(body.max_row, 2).alignment = Alignment(wrap_text=True, vertical='top')
        ws.append(['言及', '語句', '前後の本文', '状態', 'A', 'B', 'C', 'D', 'E', '判定', '他の答え', '確かめ方', 'メモ'])
        for c in ws[3]:
            c.font = Font(bold=True)
        cx = {k: conclusions(srcs[k].get(rid)) for k in srcs}
        for m in inp['mentions']:
            mid = m['id']
            answers = {}
            for k in ('H', 'L', 'S', 'F'):
                r = raw[k].get(rid, {}).get(mid)
                if r:
                    answers[k] = describe(r, cx[k].get(mid), H)
            answers.update(vchoice.get((rid, mid), {}))
            groups = collections.OrderedDict()
            for s, (k2, text) in answers.items():
                groups.setdefault(k2, {'text': text, 'srcs': []})['srcs'].append(s)
            gl = list(groups.values()); rnd.shuffle(gl)
            letters = 'ABCDE'
            key[f'{rid}#{mid}'] = {letters[i]: g['srcs'] for i, g in enumerate(gl)}
            t = inp['text']; i0 = t.find(f'⟦{mid}⟧'); i1 = t.find(f'⟦/{mid}⟧')
            ctx = re.sub(r'⟦/?m\d+⟧', '', t[max(0, i0 - 90):i0]) + '【' + re.sub(r'⟦/?m\d+⟧', '', t[i0:i1]) + '】' + re.sub(r'⟦/?m\d+⟧', '', t[i1:i1 + 90])
            state = '割れ' if len(gl) > 1 else ('全員保留' if list(groups)[0][0] in ('undetermined', 'cannot_decide') else '一致')
            stats[state] += 1
            ws.append([mid, m['quote'], ctx, state] + [g['text'] for g in gl[:5]] + [''] * (5 - min(5, len(gl))) + ['', '', '', ''])
            r = ws.max_row
            ws.row_dimensions[r].height = 150 if state != '一致' else 90
            for c in ws[r]:
                c.alignment = WRAP
            ws.cell(r, 4).fill = GRN if state == '一致' else RED
            for col in (10, 11, 12, 13):
                ws.cell(r, col).fill = YEL
            if len(gl) > 5:
                ws.cell(r, 13).value = f'（答えが{len(gl)}種類。6つ目以降は省略）'
        for col, wdt in zip('ABCDEFGHIJKLM', (6, 16, 40, 7, 38, 38, 38, 30, 30, 8, 18, 16, 20)):
            ws.column_dimensions[col].width = wdt
        ws.freeze_panes = 'A4'
    wb.save(a.out)
    json.dump(key, open(a.key, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('saved', a.out, dict(stats))


if __name__ == '__main__':
    main()
