#!/usr/bin/env python3
"""TMP-P-000144（الجلال البكري）を本伝 AIND-D07537 に統合する（WK 裁定 2026-12-17）。リポジトリの根から一度だけ流したもの（記録用）。"""
import glob

RESP = ('    <respStmt>\n        <resp xml:lang="ja">修正（人物同定の付け替え・2026-12-17 WK 裁定）</resp>\n'
        '        <note xml:lang="ja">#TMP-P-000144 → #AIND-D07537（{what}）。金の試行で、モデルが同じ人物の本伝を答え、WK が採ったことから見つかった。'
        '根拠は docs/accuracy/merge_tmp144_20261217/README.md。</note>\n'
        '        <persName>claude-opus-5-5-merge-tmp144</persName>\n        <date when="2026-12-17"/>\n    </respStmt>\n')
WHY = ('【2026-12-17 統合】旧 #TMP-P-000144 → #AIND-D07537。AIND-D07537 の見出しに «ويعرف بالجلال البكري»（807年生、891年没、カイロのシャーフィイー派法学者）。'
       'B88 で「本伝は corpus に未検出」として TMP を維持したのは見落とし。WK 裁定 2026-12-17。')


def rep(s, a, b, n=1):
    assert s.count(a) == n, (a[:60], s.count(a))
    return s.replace(a, b)


def save(f, s, what):
    k = s.rindex('</person>')
    s = s[:k] + RESP.format(what=what) + s[k:]
    open(f, 'w', encoding='utf-8').write(s); print('ok', f)


# AIND-D07519：師弟 relation n2（本項主＝師、الجلال البكري＝弟子）と mention event n1
(f,) = glob.glob('Individuals/*/AIND-D07519_*.xml'); s = open(f, encoding='utf-8').read()
s = rep(s, 'active="#AIND-D07519" passive="#TMP-P-000144">', 'active="#AIND-D07519" passive="#AIND-D07537">')
s = rep(s, '<note xml:lang="ja">الجلال البكري＝TMP-P-000144（ID-Master 登録名一致、repo D01034 でも同番号）。corpus に独立本伝は未検出。',
        f'<note xml:lang="ja">{WHY}</note>\n            <note xml:lang="ja">（旧）الجلال البكري＝TMP-P-000144（ID-Master 登録名一致、repo D01034 でも同番号）。corpus に独立本伝は未検出。')
s = rep(s, '<persName ref="#TMP-P-000144">الجلال البكري</persName>', '<persName ref="#AIND-D07537">الجلال البكري</persName>')
save(f, s, 'relation n2 と mention event n1 の2か所')

# AIND-D01034：師弟 relation n2（«والبكري»、الجلال البكري＝師）
(f,) = glob.glob('Individuals/*/AIND-D01034_*.xml'); s = open(f, encoding='utf-8').read()
old = '<relation type="personal" subtype="teacher" n="2" active="#TMP-P-000144" passive="#AIND-D01034">\n            <desc type="method" xml:lang="en">ishtaghala</desc>\n'
s = rep(s, old, old.replace('#TMP-P-000144', '#AIND-D07537') +
        f'            <note xml:lang="ja">{WHY} 本文 «ممن يشتغل عند الزين زكريا والبكري» の البكري。</note>\n')
save(f, s, 'relation n2')

# 典拠表
p = 'authority/persons_registry.tsv'
lines = open(p, encoding='utf-8').read().split('\n')
for i, l in enumerate(lines):
    c = l.split('\t')
    if c[0] == 'TMP-P-000144':
        assert c[1] == 'active'
        c[1], c[2] = 'merged', 'AIND-D07537'
        c[7] = (c[7] + ' | ' if c[7] else '') + '2026-12-17 本伝 AIND-D07537（ويعرف بالجلال البكري）に統合（使用は AIND-D07519・D01034）。WK 裁定 2026-12-17'
        lines[i] = '\t'.join(c); print('registry', lines[i][:120])
open(p, 'w', encoding='utf-8').write('\n'.join(lines))
