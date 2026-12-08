#!/usr/bin/env python3
"""PR #152 校閲のあとの WK 裁定（2026-12-08）の適用。リポジトリの根から一度だけ流したもの（記録用）。
1. 「（旧）」を判断の文の前に移し、まだ正しい説明の文と分けた（15レコード）。
2. AIND-D04453・D03466・D01825 を #AIND-D05979、cert medium（event 側）に。
3. AIND-D01004：師弟 relation に cert medium と note、cultural event に @when。
"""
import glob

WHY = ('「بيض له」「جرده」「في ذيله」は ابن فهد のマッカ史の補遺（ذيل）に項を立てたことをいう。'
       '補遺を書いたのは النجم と本文が名指しする（AIND-D01634「ذكره النجم بن فهد في ذيله على التقي الفاسي」、'
       'AIND-D07335・D07807「النجم عمر بن فهد في معجمه وذيله」）。'
       'التقي の補遺（ذيل طبقات الحفاظ）はハディース学者の名簿で、マッカ史の補遺はコーパスに見えない。')
RESP = ('    <respStmt>\n        <resp xml:lang="ja">修正（ابن فهد の付け替え・2026-12-08 WK 裁定）</resp>\n'
        '        <note xml:lang="ja">{note}根拠は docs/accuracy/ibn_fahd_dhayl_20261208/README.md。</note>\n'
        '        <persName>claude-opus-5-5-ibn-fahd</persName>\n        <date when="2026-12-08"/>\n    </respStmt>\n')
RESP_OLD = '根拠は docs/accuracy/ibn_fahd_dhayl_20261208/README.md。</note>'
RESP_ADD = '「（旧）」は判断の文の前に置き、まだ正しい説明の文と分けた（校閲のあとの WK 裁定）。' + RESP_OLD


def path(i):
    (f,) = glob.glob(f'Individuals/*/AIND-{i}_*.xml')
    return f


def edit(i, pairs, resp_note=None, split=False):
    f = path(i)
    s = open(f, encoding='utf-8').read()
    for a, b in pairs:
        assert s.count(a) == 1, (i, a[:60])
        s = s.replace(a, b)
    if split:
        k = s.rindex(RESP_OLD)
        s = s[:k] + RESP_ADD + s[k + len(RESP_OLD):]
    if resp_note:
        k = s.rindex('</person>')
        s = s[:k] + RESP.format(note=resp_note) + s[k:]
    open(f, 'w', encoding='utf-8').write(s)
    print('ok', i)


# 1. 「（旧）」の位置
SPLIT = {
    'D02820': ('（旧）Pattern A。「جرده … هكذا」＝イブン・ファハドが（名のみを）このように裸で書き出した。没年なしの',
               'Pattern A。「جرده … هكذا」＝イブン・ファハドが（名のみを）このように裸で書き出した。（旧）没年なしの'),
    'D04278': ('（旧）Pattern A。没年不明 → 規則により #AIND-D09211 cert low（「ذيله」がどの ابن فهد の『ذيل』かは原文から確定できない。TMP-T は発行しない）。「كتبته تخمينا」＝サハーウィーは推測で（9世紀人として）本項を立てた。初版は',
               'Pattern A。「كتبته تخمينا」＝サハーウィーは推測で（9世紀人として）本項を立てた。「ذيله」に TMP-T は発行しない。（旧）没年不明 → 規則により #AIND-D09211 cert low（「ذيله」がどの ابن فهد の『ذيل』かは原文から確定できない）。初版は'),
    'D04613': ('（旧）Pattern A（بيض له＝見出しのみ立てて本文を空白にした）。限定語の',
               'Pattern A（بيض له＝見出しのみ立てて本文を空白にした）。（旧）限定語の'),
    'D04813': ('（旧）Pattern A。没年 844（≤871）につき #AIND-D09211（cert low）。「ذيله」は repo 先例（D04278・D04286）に従い bibl（ref なし）。初版の',
               'Pattern A。「ذيله」は repo 先例（D04278・D04286）に従い bibl（ref なし）。（旧）没年 844（≤871）につき #AIND-D09211（cert low）。初版の'),
    'D05978': ('（旧）Pattern A。「بيض له」＝イブン・ファハドが（没年等を）空欄にした。限定語のない ابن فهد、没年不明（幼少で没したらしい）→ 振り分け規則により #AIND-D09211、cert low。初版は統制外 subtype「biographer」relation。「كأنه مات صغيرا」はサハーウィーの推測のため death 要素は立てない。',
               'Pattern A。「كأنه مات صغيرا」はサハーウィーの推測のため death 要素は立てない。（旧）「بيض له」＝イブン・ファハドが（没年等を）空欄にした。限定語のない ابن فهد、没年不明（幼少で没したらしい）→ 振り分け規則により #AIND-D09211、cert low。初版は統制外 subtype「biographer」relation。'),
    'D05161': ('（旧）Pattern A（「جرده」＝名のみ抜き出して記録）。没年不明',
               'Pattern A（「جرده」＝名のみ抜き出して記録）。（旧）没年不明'),
    'D07542': ('（旧）Pattern A（بيض له＝第三者による記載）。ابن فهد は限定語なし・本項主は幼少で没（生842）→ ブリーフの',
               'Pattern A（بيض له＝第三者による記載）。本項主は幼少で没（生842）。（旧）ابن فهد は限定語なし → ブリーフの'),
    'D04197': ('（旧）Pattern A（بيض له）。没年不明', 'Pattern A（بيض له）。（旧）没年不明'),
    'D04286': ('（旧）Pattern A。没年不明', 'Pattern A。（旧）没年不明'),
    'D05241': ('（旧）Pattern A。没年不明', 'Pattern A。（旧）没年不明'),
    'D05367': ('（旧）Pattern A。「بيض له」', 'Pattern A。（旧）「بيض له」'),
    'D05540': ('（旧）Pattern A（「بيض له」＝伝記の場所を空けたまま＝未完稿）。没年不明',
               'Pattern A。（旧）「بيض له」＝伝記の場所を空けたまま＝未完稿。没年不明'),
    'D05941': ('（旧）Pattern A。「بيض له」', 'Pattern A。（旧）「بيض له」'),
    'D07899': ('（旧）Pattern A。「بيض له」', 'Pattern A。（旧）「بيض له」'),
    'D03022': ('（旧）第三者による言及・記録(Pattern A)。没年が', '第三者による言及・記録(Pattern A)。（旧）没年が'),
}
for i, pair in SPLIT.items():
    edit(i, [pair], split=True)

# 2a. AIND-D04453
edit('D04453', [(
    '    <event type="cultural" subtype="mention" n="2" when-custom="0897" when="1491">\n'
    '        <desc xml:lang="ar">جرده ابن فهد وهو في سنة سبع وتسعين في الأحياء</desc>\n'
    '        <persName ref="#AIND-D03985">ابن فهد</persName>\n'
    '        <note xml:lang="ja">Pattern A。897年時点で存命',
    '    <event type="cultural" subtype="mention" n="2" cert="medium">\n'
    '        <desc xml:lang="ar">جرده ابن فهد</desc>\n'
    '        <persName ref="#AIND-D05979">ابن فهد</persName>\n'
    '        <note xml:lang="ja">Pattern A。（旧）897年時点で存命'), (
    '897年＝1491-11-13 起点（グレゴリオ暦）。</note>\n    </event>\n',
    '897年＝1491-11-13 起点（グレゴリオ暦）。</note>\n'
    '        <note xml:lang="ja">【2026-12-08 付け替え】旧 #AIND-D03985 → #AIND-D05979、cert medium（event 側＝規則43）。「جرده」は'
    ' ابن فهد のマッカ史の補遺（ذيل）に名だけを書き出したことをいう。' + WHY[WHY.index('補遺を書いたのは'):] +
    '「وهو في سنة سبع وتسعين في الأحياء」はサハーウィー自身の注記で、ابن فهد の記述ではない（同じ言い方 AIND-D06020'
    '「وهو في سنة إحدى وتسعين في الأحياء」、AIND-D08038「وهو في سنة تسع وتسعين في الأحياء」）。存命の注記は没年ではないので、'
    '没年>885 の規則（→ D03985）は当たらない。897年の日付はこの event から外し、存命の注記として state（status）n1 に移した。'
    '取り決め（WK 2026-12-08）。PR #152 の校閲で見つかったもの。</note>\n    </event>\n'
    '    <state n="1" type="status" when-custom="0897" when="1491">\n'
    '        <label xml:lang="ar">وهو في سنة سبع وتسعين في الأحياء</label>\n'
    '        <label xml:lang="ar-Latn">wa-huwa fī sanat sabʿ wa-tisʿīn fī al-aḥyāʾ</label>\n'
    '        <note xml:lang="ja">897年に存命（サハーウィーの注記）。897年＝1491-11-13 起点（グレゴリオ暦）。もとは mention event n2 にあった日付。</note>\n'
    '    </state>\n')],
    resp_note='event n2（mention）の ابن فهد #AIND-D03985 → #AIND-D05979、cert medium。desc を「جرده ابن فهد」にし、'
              '「وهو في سنة سبع وتسعين في الأحياء」と897年の日付を state（status）n1 に移した。')

# 2b. AIND-D03466
edit('D03466', [(
    '    <event type="cultural" subtype="mention">\n'
    '        <desc xml:lang="ar">ذكره ابن فهد في الذيل</desc>\n'
    '        <persName ref="#AIND-D09211">ابن فهد</persName>\n'
    '        <bibl xml:lang="ar">الذيل</bibl>\n    </event>\n',
    '    <event type="cultural" subtype="mention" cert="medium">\n'
    '        <desc xml:lang="ar">ذكره ابن فهد في الذيل</desc>\n'
    '        <persName ref="#AIND-D05979">ابن فهد</persName>\n'
    '        <bibl xml:lang="ar">الذيل</bibl>\n'
    '        <note xml:lang="ja">【2026-12-08 付け替え】旧 #AIND-D09211（cert なし）→ #AIND-D05979、cert medium（event 側＝規則43）。'
    '「ذكره ابن فهد في الذيل」は ابن فهد のマッカ史の補遺の項。' + WHY[WHY.index('補遺を書いたのは'):] +
    '没年867年による振り分け（≤871 → D09211 low）より、補遺の型を先に当てる。取り決め（WK 2026-12-08）。PR #152 の校閲で見つかったもの。</note>\n'
    '    </event>\n')],
    resp_note='event（mention）の ابن فهد #AIND-D09211（cert なし）→ #AIND-D05979、cert medium。')

# 2c. AIND-D01825
edit('D01825', [(
    '<event type="cultural" subtype="mention" n="4"><persName ref="#AIND-D09211">ابن فهد</persName>'
    '<note xml:lang="en">Ibn Fahd recorded his death; in his dhayl he named the father as Ḥusayn b. Muḥammad.</note></event>',
    '<event type="cultural" subtype="mention" n="4" cert="medium"><desc xml:lang="ar">أرخه ابن فهد وسمي في ذيله أباه حسين بن محمد</desc>'
    '<persName ref="#AIND-D05979">ابن فهد</persName>'
    '<note xml:lang="en">Ibn Fahd recorded his death; in his dhayl he named the father as Ḥusayn b. Muḥammad.</note>'
    '<note xml:lang="ja">【2026-12-08 付け替え】旧 #AIND-D09211（cert なし）→ #AIND-D05979、cert medium（event 側＝規則43）。'
    '死を記録した ابن فهد と「في ذيله」の ابن فهد は同じ人で、ابن فهد のマッカ史の補遺の項。' + WHY[WHY.index('補遺を書いたのは'):] +
    '没年858年による振り分け（≤871 → D09211 low）より、補遺の型を先に当てる。desc を足した。取り決め（WK 2026-12-08）。PR #152 の校閲で見つかったもの。</note></event>')],
    resp_note='event n4（mention）の ابن فهد #AIND-D09211（cert なし）→ #AIND-D05979、cert medium。desc を足した。')

# 3. AIND-D01004
edit('D01004', [(
    '<relation type="personal" subtype="teacher" n="1" active="#AIND-D01004" passive="#AIND-D09211">\n'
    '            <desc type="method" ref="#TMP-S-00004" xml:lang="ar">أجاز | إجازة</desc>\n'
    '            <event type="teaching" when-custom="0819-01" when="1416-03"/>\n',
    '<relation type="personal" subtype="teacher" n="1" active="#AIND-D01004" passive="#AIND-D09211" cert="medium">\n'
    '            <desc type="method" ref="#TMP-S-00004" xml:lang="ar">أجاز | إجازة</desc>\n'
    '            <event type="teaching" when-custom="0819-01" when="1416-03"/>\n'
    '            <note xml:lang="ja">「روى عنه ابن فهد فإنه أجاز له في استدعاء مؤرخ بالمحرم سنة تسع عشرة」。819年の申請は836年ラジャブ月より前なので、'
    '取り決め（استدعاء ابن فهد、WK 2026-12-08）により التقي #AIND-D09211、cert medium。'
    'النجم（812年生）が父の申請で受けた可能性も残る。</note>\n'), (
    '<event type="cultural" n="1" when-custom="0819-01" cert="high">',
    '<event type="cultural" n="1" when-custom="0819-01" when="1416-03" cert="high">')],
    resp_note='師弟 relation n1（passive #AIND-D09211）に cert medium と note を足した。cultural event n1 に @when 1416-03 を足した'
              '（relation 側と揃えた）。')
