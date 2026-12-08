#!/usr/bin/env python3
"""«استدعاء ابن فهد» → al-Najm ʿUmar b. Fahd, AIND-D05979 (WK 2026-12-08). Run once from the repository root."""
import glob

RESP = ('    <respStmt>\n'
        '        <resp xml:lang="ja">修正（ابن فهد の付け替え・2026-12-08 WK 裁定）</resp>\n'
        '        <note xml:lang="ja">{}根拠は docs/accuracy/ibn_fahd_najm_20261208/README.md。</note>\n'
        '        <persName>claude-opus-5-5-ibn-fahd</persName>\n'
        '        <date when="2026-12-08"/>\n'
        '    </respStmt>\n')
WHY = ('836年の استدعاء は النجم عمر بن فهد のもの（AIND-D08077「في استدعاء النجم بن فهد المؤرخ برجب سنة ست وثلاثين」、'
       'AIND-D11093「كتبه صاحبنا ابن فهد في استدعائه المؤرخ برجب سنة ست وثلاثين」）。名のない「استدعاء ابن فهد」で日付の読めるものは'
       'すべて836〜843年。取り決め（WK 2026-12-08）により #AIND-D05979、cert medium。')

EDITS = {
 'AIND-D04490': [
  ('<relation type="personal" subtype="other" n="4" active="#AIND-D09211" passive="#AIND-D04490"><desc xml:lang="ar">باستدعاء ابن فهد المؤرخ</desc><note xml:lang="ja">歴史家 ابن فهد（836年時点の「المؤرخ」＝التقي ابن فهد、#AIND-D09211）が本項主のためにイジャーザを申請（استدعاء）した。',
   '<relation type="personal" subtype="other" n="4" active="#AIND-D05979" passive="#AIND-D04490" cert="medium"><desc xml:lang="ar">باستدعاء ابن فهد المؤرخ</desc><note xml:lang="ja">ابن فهد が本項主のためにイジャーザを申請（استدعاء）した。「المؤرخ」は「〜付けの」（日付）で、「歴史家」ではない。【2026-12-08 付け替え】旧 #AIND-D09211（「المؤرخ」を歴史家と読んで التقي とした）→ #AIND-D05979。' + WHY),
  ('歴史家イブン・ファハドの申請により、ヒジュラ暦836年ラジャブ月19日付で多数の人々が彼にイジャーザを与えた。',
   'ヒジュラ暦836年ラジャブ月19日付のイブン・ファハドの申請により、多数の人々が彼にイジャーザを与えた。'),
  ('at the request of the historian Ibn Fahd, dated the 19th of Rajab 836.',
   'at the request of Ibn Fahd dated the 19th of Rajab 836.'),
 ],
 'AIND-D06628': [
  ('active="#AIND-D09211" passive="#AIND-D06628" cert="low"><desc xml:lang="ar">ابن فهد</desc>',
   'active="#AIND-D05979" passive="#AIND-D06628" cert="medium"><desc xml:lang="ar">ابن فهد</desc>'),
  ('初版は統制外 subtype「solicitor of ijaza」。</note></relation>',
   '初版は統制外 subtype「solicitor of ijaza」。【2026-12-08 付け替え】旧 #AIND-D09211（cert low）→ #AIND-D05979。本項の申請も「في سنة ست وثلاثين」。' + WHY + '</note></relation>'),
 ],
 'AIND-D07681': [
  ('<persName ref="#AIND-D09211" cert="low">ابن فهد</persName><note xml:lang="ja">初版の統制外 subtype「applicant for ijaza」relation を event に変換。استدعاء の ابن فهد は限定語なし・本項主の没年 860（≦871）→ ブリーフの振り分けにより التقي بن فهد ＝ #AIND-D09211、cert low。</note>',
   '<persName ref="#AIND-D05979" cert="medium">ابن فهد</persName><note xml:lang="ja">初版の統制外 subtype「applicant for ijaza」relation を event に変換。【2026-12-08 付け替え】旧 #AIND-D09211（没年による振り分け、cert low）→ #AIND-D05979。' + WHY + '</note>'),
  ('<event type="cultural" subtype="mention" n="3"><desc xml:lang="ar">وتكررت تسمية ابن فهد لأبيه بمحمد وهو غلط</desc><persName ref="#AIND-D09211" cert="low">ابن فهد</persName><note xml:lang="ja">Pattern A（第三者による記載への言及）。</note>',
   '<event type="cultural" subtype="mention" n="3" cert="medium"><desc xml:lang="ar">وتكررت تسمية ابن فهد لأبيه بمحمد وهو غلط</desc><persName ref="#AIND-D05979">ابن فهد</persName><note xml:lang="ja">Pattern A（第三者による記載への言及。cert は event 側＝規則43）。【2026-12-08 付け替え】旧 #AIND-D09211（cert low）→ #AIND-D05979。同じ文の前半「باستدعاء ابن فهد」を受け、その申請の名簿で父の名を繰り返し誤ったと読む。</note>'),
 ],
}
NOTE = {'AIND-D04490': 'relation 1 件 #AIND-D09211 → #AIND-D05979、訳文（日英）の「歴史家」を削除。',
        'AIND-D06628': 'relation 1 件 #AIND-D09211 → #AIND-D05979（cert low → medium）。',
        'AIND-D07681': 'event 2 件の persName #AIND-D09211 → #AIND-D05979（cert low → medium。n3 は cert を event 側へ＝規則43）。'}

for rid, eds in EDITS.items():
    (f,) = glob.glob(f'Individuals/*/{rid}_*.xml')
    s = open(f, encoding='utf-8').read()
    for old, new in eds:
        assert s.count(old) == 1, (rid, old[:60])
        s = s.replace(old, new)
    i = s.rindex('</person>')
    s = s[:i] + RESP.format(NOTE[rid]) + s[i:]
    open(f, 'w', encoding='utf-8').write(s)
    print('ok', f)
