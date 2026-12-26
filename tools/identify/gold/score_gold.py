#!/usr/bin/env python3
"""金の試行の正解を、WK の確認（make_review.py の xlsx に記入したもの）から確定し、各実行を採点する。

python3 score_gold.py --review REVIEW.xlsx --key KEY.json --gold GOLD_DIR --inputs INPUTS --overrides OVR.json --out OUTDIR
- 判定の記号 → KEY.json でその記号にまとめた答え（最初の出所の判定と番号）。
- 空欄の行（「一致」）→ その1種類の答え（WK 2026-12-17：目を通してそのまま採った）。
- OVR.json：{"AIND-Dxxxxx#mN": {"verdict": ..., "id": ..., "why": ...}}（「他」と、記号を後から直したもの）。
- 判定の類：identified（番号）／none（not_found・out_of_scope）／extraction_error／undetermined（保留。検証役の cannot_decide を含む）。
- 正解が undetermined の言及は、正答率の分母から外して別に数える。
出力：gold.json（確定した正解）、scores.tsv（実行ごと）、per_mention.tsv（言及ごと・実行ごと）。
"""
import os, sys, json, glob, argparse, collections, unicodedata, csv
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'trial'))
from results import load_inputs, load_run, conclusions
import openpyxl

NONE = ('not_found', 'out_of_scope')


def cls(verdict, i):
    if verdict == 'identified' and i:
        return ('identified', i)
    if verdict in NONE:
        return ('none', '')
    if verdict == 'extraction_error':
        return ('extraction_error', '')
    return ('undetermined', '')       # undetermined, cannot_decide, same_as without target, missing


def main():
    ap = argparse.ArgumentParser()
    for k in ('review', 'key', 'gold', 'inputs', 'overrides', 'out'):
        ap.add_argument('--' + k, required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    key = json.load(open(a.key, encoding='utf-8'))
    ovr = json.load(open(a.overrides, encoding='utf-8'))
    inputs = load_inputs(a.inputs)
    runs = {k: load_run(os.path.join(a.gold, 'runs', k)) for k in ('H', 'L', 'S', 'F', 'HL_S', 'HL_F')}
    cx = {k: {rid: conclusions(d) for rid, d in r.items()} for k, r in runs.items()}
    vsrc = {}
    for X in ('HL_S', 'HL_F'):
        for f in glob.glob(os.path.join(a.gold, 'verify', X, 'runs', 'V', '*.json')):
            d = json.load(open(f, encoding='utf-8')); c = (d.get('answer') or {}).get('choice')
            vsrc[(f'V_{X}', d['record'], d['mention'])] = cls('identified', c) if str(c).startswith(('AIND', 'TMP')) else ('undetermined', '')
        rr = load_run(os.path.join(a.gold, 'verify', X, 'runs', 'V_renew'))
        for rid, d in rr.items():
            for mid, c in conclusions(d).items():
                vsrc[(f'R_{X}', rid, mid)] = cls(c['verdict'], c.get('id'))

    def answer(src, rid, mid):
        if src in cx:
            c = cx[src].get(rid, {}).get(mid)
            return cls(c['verdict'], c.get('id')) if c else ('undetermined', '')
        return vsrc.get((src, rid, mid), ('undetermined', ''))

    wb = openpyxl.load_workbook(a.review, data_only=True)
    gold = {}
    for ws in wb.worksheets:
        if not ws.title[:2].isdigit():
            continue
        rid = ws.cell(1, 2).value
        for r in ws.iter_rows(min_row=4, values_only=True):
            if not r[0]:
                continue
            k = f'{rid}#{r[0]}'
            letter = unicodedata.normalize('NFKC', str(r[9] or '')).strip()
            how = str(r[11] or '').strip()
            if k in ovr:
                g = dict(ovr[k]); g.setdefault('source', 'WK（他の答え・後の確認）')
            elif letter:
                srcs = key[k][letter]
                v, i = answer(srcs[0], rid, r[0])
                g = {'verdict': v, 'id': i, 'source': f'WK が {letter} を選んだ'}
            else:
                groups = key[k]
                assert len(groups) == 1, (k, 'blank but split')
                v, i = answer(list(groups.values())[0][0], rid, r[0])
                g = {'verdict': v, 'id': i, 'source': '一致（WK が目を通してそのまま採った）'}
            g.update({'state': r[3], 'how': how, 'memo': str(r[12] or '').strip()})
            gold[k] = g
    json.dump(gold, open(os.path.join(a.out, 'gold.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    def score(name, src_fn, keys):
        s = collections.Counter()
        rows = []
        for k in keys:
            g = gold[k]; rid, mid = k.split('#')
            m = src_fn(rid, mid)
            if m is None:
                continue
            gv, gi = g['verdict'], g['id']; mv, mi = m
            if gv == 'undetermined':
                out = 'gold undetermined'
            elif mv == 'undetermined':
                out = 'abstained'
            elif gv == 'identified':
                out = 'correct' if (mv, mi) == (gv, gi) else ('WRONG LINK' if mv == 'identified' else 'missed entry')
            else:
                out = 'correct' if mv == gv else ('WRONG LINK' if mv == 'identified' else 'other class')
            s[out] += 1
            rows.append((name, rid, mid, g['state'], f'{gv} {gi}'.strip(), f'{mv} {mi}'.strip(), out))
        decided = sum(v for k2, v in s.items() if k2 != 'gold undetermined')
        return s, decided, rows

    allk = list(gold)
    openk = [k for k in allk if k.split('#')[1] in {m['id'] for m in (load_inputs(os.path.join(a.gold, 'inputs_open')).get(k.split('#')[0]) or {'mentions': []})['mentions']}]
    plan = [('H (claude-haiku-5-5)', lambda r, m: answer('H', r, m), allk),
            ('L (gpt-6-luna)', lambda r, m: answer('L', r, m), allk),
            ('H+L>S (Sonnet)', lambda r, m: answer('HL_S', r, m), allk),
            ('H+L>F (Flash)', lambda r, m: answer('HL_F', r, m), allk),
            ('S alone on the open mentions', lambda r, m: answer('S', r, m), openk),
            ('F alone on the open mentions', lambda r, m: answer('F', r, m), openk),
            ('H+L agree (settled part)', lambda r, m: answer('HL_S', r, m), [k for k in allk if k not in openk])]
    out_rows, per = [], []
    for name, fn, keys in plan:
        s, dec, rows = score(name, fn, keys)
        per += rows
        out_rows.append([name, len(keys), dec, s['correct'], s['WRONG LINK'], s['missed entry'], s['other class'], s['abstained'],
                         s['gold undetermined'], f"{s['correct'] / dec:.3f}" if dec else ''])
    hdr = ['run', 'mentions', 'gold decided', 'correct', 'WRONG LINK', 'missed entry', 'other class', 'abstained', 'gold undetermined', 'accuracy']
    with open(os.path.join(a.out, 'scores.tsv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh, delimiter='\t'); w.writerow(hdr); w.writerows(out_rows)
    with open(os.path.join(a.out, 'per_mention.tsv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh, delimiter='\t'); w.writerow(['run', 'record', 'mention', 'state', 'gold', 'model', 'outcome']); w.writerows(per)
    gc = collections.Counter(g['verdict'] for g in gold.values())
    print('gold:', dict(gc), '| sources:', dict(collections.Counter(g['source'].split('（')[0] for g in gold.values())))
    print('\t'.join(hdr))
    for r in out_rows:
        print('\t'.join(map(str, r)))


if __name__ == '__main__':
    main()
