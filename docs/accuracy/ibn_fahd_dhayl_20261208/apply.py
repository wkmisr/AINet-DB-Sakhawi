#!/usr/bin/env python3
"""«بيض له ابن فهد», «جرده ابن فهد», «ابن فهد في ذيله» → al-Najm ʿUmar b. Fahd, AIND-D05979 (WK 2026-12-08). Run once from the repository root."""
import re, glob
IDS = ['D04197', 'D04813', 'D04278', 'D04613', 'D04286', 'D02820', 'D02671', 'D02745', 'D02444', 'D05367',
       'D05978', 'D05941', 'D05540', 'D05161', 'D05241', 'D03366', 'D07899', 'D07542', 'D03767']
PHR = re.compile(r'بيض له ابن فهد|جرده ابن فهد|ابن فهد في ذيله')
EV = re.compile(r'<event (?P<a>[^>]*?[^/])>(?P<b>(?:(?!</event>).)*?)</event>', re.S)
WHY = ('【2026-12-08 付け替え】旧 #{old} → #AIND-D05979、cert medium（event 側＝規則43）。「بيض له」「جرده」「في ذيله」は ابن فهد の'
       'マッカ史の補遺（ذيل）に項を立てたことをいう。補遺を書いたのは النجم と本文が名指しする（AIND-D01634「ذكره النجم بن فهد في ذيله على التقي الفاسي」、'
       'AIND-D07335・D07807「النجم عمر بن فهد في معجمه وذيله」）。التقي の補遺（ذيل طبقات الحفاظ）はハディース学者の名簿で、マッカ史の補遺はコーパスに見えない。取り決め（WK 2026-12-08）。')
RESP = ('    <respStmt>\n        <resp xml:lang="ja">修正（ابن فهد の付け替え・2026-12-08 WK 裁定）</resp>\n'
        '        <note xml:lang="ja">event{n}（mention）の ابن فهد #{old} → #AIND-D05979、cert medium。根拠は docs/accuracy/ibn_fahd_dhayl_20261208/README.md。</note>\n'
        '        <persName>claude-opus-5-5-ibn-fahd</persName>\n        <date when="2026-12-08"/>\n    </respStmt>\n')
for i in IDS:
    (f,) = glob.glob(f'Individuals/*/AIND-{i}_*.xml')
    s = open(f, encoding='utf-8').read()
    hits = [m for m in EV.finditer(s) if 'subtype="mention"' in m['a'] and PHR.search(m['b'])]
    assert len(hits) == 1, (i, len(hits))
    m = hits[0]; a, b = m['a'], m['b']
    old = re.search(r'<persName ref="#([^"]+)"', b)[1]
    assert old in ('AIND-D09211', 'NEEDID'), (i, old)
    a2 = re.sub(r'\s*cert="\w+"', '', a) + ' cert="medium"'
    b2 = re.sub(r'<persName ref="#[^"]+"(?: cert="\w+")?>', '<persName ref="#AIND-D05979">', b, count=1)
    note = WHY.format(old=old)
    b2 = b2.rstrip() + f'\n        <note xml:lang="ja">{note}</note>\n    '
    s = s[:m.start()] + f'<event {a2}>{b2}</event>' + s[m.end():]
    n = re.search(r'n="(\d+)"', a)
    k = s.rindex('</person>'); s = s[:k] + RESP.format(n=' n' + n[1] if n else '', old=old) + s[k:]
    open(f, 'w', encoding='utf-8').write(s); print('ok', i, old)
