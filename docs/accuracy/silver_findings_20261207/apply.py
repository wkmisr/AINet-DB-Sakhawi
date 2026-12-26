#!/usr/bin/env python3
"""Five links that the runs on reviewed records showed to be wrong (2026-12-07). Run once from the repository root.

Four provisional persons have a biography; one father was linked to the first of two cousins who stood under one
record number before the entry was divided. See README.md for the evidence.
"""
import re, glob, csv, io, sys
FIX = [  # old ref, new ref, records, reason (Japanese, goes into the relation's note), set cert
 ('TMP-P-000748', 'AIND-D03261', ['AIND-D02158'],
  '本伝 #AIND-D03261（شاذ بك من صديق الاشرفي برسباي）に付け替え。同本伝に「أحد العشرات عوضا عن بردبك المحمدي الطويل」とあり、本項の「واستقر في امرته … شاذبك من صديق」と対応する。', None),
 ('TMP-P-000576', 'AIND-D08533', ['AIND-D00592', 'AIND-D04475', 'AIND-D07177'],
  '本伝 #AIND-D08533（محمد بن محمد بن إبرهيم بن المظفر الشريف الشمس الحسيني البعلي、707年生「وأسمع على الحجار الصحيح」「مات على رأس القرن」）に付け替え。バアルバックで الحجار から『サヒーフ』を伝えるシャリーフ・フサイニーで、名・地・伝承が一致する。', None),
 ('TMP-P-000751', 'AIND-D02697', ['AIND-D02182', 'AIND-D07318'],
  '本伝 #AIND-D02697（حسين بن حسن … الجمال أبو محمد … الشيرازي المقرىء الشافعي نزيل الحرمين ويعرف بالفتحى、814年生）に付け替え。', None),
 ('TMP-P-000978', 'AIND-D00151', ['AIND-D00459'],
  '本伝 #AIND-D00151（إبراهيم بن عبد الغني … سعد الدين … ويعرف كسلفه بابن الجيعان）に付け替え。父の本伝 #AIND-D00333 に「زوجه القاضي سعد الدين إبراهيم بن الجيعان ابنته واستولدها … أثكل ولده أحمد الآتي」、#AIND-D00151 に「وله ابنة … تزوجها بعض من بني مخاطة」とある。', None),
 ('AIND-D08912', 'AIND-D08912a', ['AIND-D04197'],
  '父は #AIND-D08912a（… الجمال أبو المحامد ابن الولوي أبي عبد الله … والد أبي عبد الله محمد الآتي）。#AIND-D08912 は同名の従兄（الأمين أبو اليمن بن الجمال أبي الخير、793年生）で、項の分割前は同じレコード番号の下にあった。本項の祖父のクンヤ「أبي عبد الله」と、同母の兄弟 #AIND-D09144（… بن الجمال）が #AIND-D08912a と合う。', 'high'),
]
DATE = '2026-12-07'
for old, new, recs, why, cert in FIX:
    for rid in recs:
        f = glob.glob(f'Individuals/*/{rid}_*.xml'); assert len(f) == 1, rid
        s = open(f[0], encoding='utf-8').read(); n = 0
        def rel(m):
            global n
            r = m[0]
            if not re.search(r'\b(active|passive)="#%s"' % re.escape(old), r): return r
            n += 1
            r = re.sub(r'\b(active|passive)="#%s"' % re.escape(old), lambda x: f'{x[1]}="#{new}"', r)
            if cert == 'high': r = re.sub(r'\s+cert="medium"', '', r, count=1)
            add = f'【{DATE} 付け替え】旧 #{old} → {why}'
            if '</note>' in r:
                i = r.rindex('</note>'); r = r[:i] + ' ' + add + r[i:]
            else:
                i = r.rindex('</relation>'); r = r[:i] + f'<note xml:lang="ja">{add}</note>' + r[i:]
            return r
        s = re.sub(r'<relation\b.*?</relation>', rel, s, flags=re.S)
        assert n >= 1, (rid, old)
        resp = f'''    <respStmt>
        <resp xml:lang="ja">修正（人物同定の付け替え・{DATE} WK 裁定）</resp>
        <note xml:lang="ja">#{old} → #{new}（relation {n} 件）。校閲済みレコードを正解にした同定の検証で、複数のモデルが同じ本伝を答えたことから見つかった。根拠は各 relation の note と docs/accuracy/silver_findings_20261207/README.md。</note>
        <persName>claude-fable-5-2-silver-findings</persName>
        <date when="{DATE}"/>
    </respStmt>
'''
        i = s.rindex('</respStmt>') + len('</respStmt>\n'); s = s[:i] + resp + s[i:]
        open(f[0], 'w', encoding='utf-8').write(s); print(rid, old, '->', new, n)
# registry: the four provisional rows are merged into the entries
p = 'authority/persons_registry.tsv'; csv.field_size_limit(10 ** 9)
rows = list(csv.DictReader(open(p, encoding='utf-8', newline=''), delimiter='\t')); cols = list(rows[0])
for r in rows:
    for old, new, recs, why, cert in FIX:
        if r['id'] == old and old.startswith('TMP-P-'):
            assert r['status'] == 'active'
            r['status'], r['target'] = 'merged', new
            r['history'] = (r['history'] + ' ／ ' if r['history'] else '') + f'{DATE} 本伝 {new} に統合（使用は {"・".join(recs)}）。WK 裁定 {DATE}'
buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=cols, delimiter='\t', lineterminator='\n'); w.writeheader(); w.writerows(rows)
open(p, 'w', encoding='utf-8', newline='').write(buf.getvalue())
