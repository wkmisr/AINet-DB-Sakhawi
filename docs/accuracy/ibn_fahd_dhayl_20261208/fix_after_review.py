#!/usr/bin/env python3
"""PR #152 の校閲（2026-12-08）で必須とされた直し。リポジトリの根から一度だけ流したもの（記録用）。
1. 19レコードの付け替えの note と apply.py の「التقي の補遺はコーパスに見えない」を正確な文に。
2. AIND-D03022 «هكذا جرده ابن فهد» の取りこぼしを、19件と同じ形で付け替え。
"""
import re, glob
OLD = 'التقي の補遺はコーパスに見えない。'
NEW = 'التقي の補遺（ذيل طبقات الحفاظ）はハディース学者の名簿で、マッカ史の補遺はコーパスに見えない。'
IDS = ['D04197', 'D04813', 'D04278', 'D04613', 'D04286', 'D02820', 'D02671', 'D02745', 'D02444', 'D05367',
       'D05978', 'D05941', 'D05540', 'D05161', 'D05241', 'D03366', 'D07899', 'D07542', 'D03767']
for i in IDS:
    (f,) = glob.glob(f'Individuals/*/AIND-{i}_*.xml')
    s = open(f, encoding='utf-8').read()
    assert s.count('【2026-12-08 付け替え】') == 1 and s.count(OLD) == 1, i
    open(f, 'w', encoding='utf-8').write(s.replace(OLD, NEW)); print('note', i)

(f,) = glob.glob('Individuals/*/AIND-D03022_*.xml')
s = open(f, encoding='utf-8').read()
a = ('    <event type="cultural" subtype="mention" n="90">\n        <desc xml:lang="ar">ابن فهد</desc>\n'
     '        <persName role="mentioner" ref="#AIND-D09211" cert="low">ابن فهد</persName>\n')
b = ('    <event type="cultural" subtype="mention" n="90" cert="medium">\n        <desc xml:lang="ar">هكذا جرده ابن فهد</desc>\n'
     '        <persName role="mentioner" ref="#AIND-D05979">ابن فهد</persName>\n')
assert s.count(a) == 1
s = s.replace(a, b)
oldnote = '<note xml:lang="ja">第三者による言及・記録(Pattern A)。没年が871以前のため'
assert s.count(oldnote) == 1
s = s.replace(oldnote, '<note xml:lang="ja">（旧）第三者による言及・記録(Pattern A)。没年が871以前のため')
why = ('【2026-12-08 付け替え】旧 #AIND-D09211 → #AIND-D05979、cert medium（event 側＝規則43）。旧 note の「没年が871以前」は原文に没年がなく誤り。'
       '「بيض له」「جرده」「في ذيله」は ابن فهد のマッカ史の補遺（ذيل）に項を立てたことをいう。補遺を書いたのは النجم と本文が名指しする'
       '（AIND-D01634「ذكره النجم بن فهد في ذيله على التقي الفاسي」、AIND-D07335・D07807「النجم عمر بن فهد في معجمه وذيله」）。' + NEW +
       'desc を「ابن فهد」から「هكذا جرده ابن فهد」に広げた（前回の洗い出しで desc が短く漏れたため）。取り決め（WK 2026-12-08）。PR #152 の校閲で見つかった取りこぼし。')
k = s.index('    </event>')
s = s[:k] + f'        <note xml:lang="ja">{why}</note>\n' + s[k:]
resp = ('    <respStmt>\n        <resp xml:lang="ja">修正（ابن فهد の付け替え・2026-12-08 WK 裁定）</resp>\n'
        '        <note xml:lang="ja">event n90（mention）の ابن فهد #AIND-D09211 → #AIND-D05979、cert medium（persName 側から event 側へ）、desc を広げた。'
        '根拠は docs/accuracy/ibn_fahd_dhayl_20261208/README.md。</note>\n'
        '        <persName>claude-opus-5-5-ibn-fahd</persName>\n        <date when="2026-12-08"/>\n    </respStmt>\n')
k = s.rindex('</person>'); s = s[:k] + resp + s[k:]
open(f, 'w', encoding='utf-8').write(s); print('ok D03022')
