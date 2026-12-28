#!/usr/bin/env python3
"""判定用のビューアー（1枚の HTML）を作る。見落とし・余分の一覧の各行に、本文の前後と日本語訳を付ける。

  python3 tools/extract/make_review_viewer.py --review REVIEW_LOCAL.tsv --inputs INPUTS --out VIEWER.html \
          [--run H] [--kind person] [--provider anthropic --model claude-sonnet-5-5] [--no-translate]

- 訳はモデルに作らせる（機械訳。人は見ていない）。訳したモデル名はビューアーに表示し、訳は VIEWER.html の隣の
  *.translations.json に置いて、作り直すときに使い回す（同じ箇所を二度訳させない）。
- ビューアーと訳は本文の語句を含むので、様式のある端末の外に出さない。リポジトリにも入れない。
- 判定はブラウザの中に保存される。「結果をコピー」で出る文字列（番号と判定と所要時間だけ。本文は含まない）を
  Claude に貼る。
"""
import os, sys, csv, json, html, argparse, datetime, re
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'identify', 'trial'))
from locate import norm_with_map      # noqa: E402

KIND_JA = {'person': '人物', 'place': '地名', 'institution': '施設', 'year': '年', 'month': '月日', 'office': '官職・身分',
           'work': '著作', 'event': '出来事', 'assessment': '人物評', 'age': '年齢'}
SYSTEM = """You translate passages of al-Sakhāwī's biographical dictionary (Arabic, 9th/15th century) into Japanese for a historian
who reads Arabic and wants a quick aid, not a polished version.

The passage has one phrase marked ⟦ … ⟧. Return one JSON object and nothing else:
{"ja": "<Japanese translation of the whole passage, faithful and plain; put the translation of the marked phrase in 【 】>",
 "phrase": "<what the marked phrase is, in Japanese, in one short line: e.g. 人名（師として）, 被伝者の父を指す語, 書名の一部, 地名, 官職名, ニスバ>"}

Rules: translate what the text says; do not identify persons beyond what is written; keep names in katakana with the Arabic
form untouched in the passage; where the passage is cut off at either end, translate what is there and mark the cut with ….
If the reading is uncertain, say so in "phrase" in a few words."""


def context(text, mp, s, e, width=170):
    rs, re_ = mp[s], mp[min(e, len(mp)) - 1] + 1
    a, b = max(0, rs - width), min(len(text), re_ + width)
    while a > 0 and not text[a - 1].isspace():
        a -= 1
    while b < len(text) and not text[b].isspace():
        b += 1
    return text[a:rs], text[rs:re_], text[re_:b], a > 0, b < len(text)


def translate(provider_name, model, before, quote, after, cut_l, cut_r, options=None):
    from providers import PROVIDERS
    import run_extract                         # noqa: F401  (drops the empty tool list from the request)
    prov = PROVIDERS[provider_name](model, dict(options or {}))
    passage = ('… ' if cut_l else '') + before + '⟦' + quote + '⟧' + after + (' …' if cut_r else '')
    turn = prov.start(SYSTEM, passage, [])
    t = turn['text'].strip()
    m = re.search(r'\{.*\}', t, re.S)
    d = json.loads(m.group(0) if m else t)
    return {'ja': str(d.get('ja', '')), 'phrase': str(d.get('phrase', '')), 'model': turn.get('model') or model}


PAGE = """<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8"><title>__TITLE__</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root { --ink:#1b1b1b; --line:#c9c4b8; --paper:#fbfaf6; --mark:#ffe08a; --accent:#1f5f8b; --ok:#2e7d4f; --ng:#a33a2a; }
* { box-sizing: border-box; }
body { margin:0; background:var(--paper); color:var(--ink); font-family:"Hiragino Sans","Yu Gothic",sans-serif; line-height:1.8; }
header { position:sticky; top:0; background:#fff; border-bottom:1px solid var(--line); padding:10px 20px; z-index:2; display:flex; gap:16px; align-items:center; flex-wrap:wrap; }
header h1 { font-size:17px; margin:0; font-weight:600; }
header .count { font-variant-numeric:tabular-nums; }
button { font:inherit; padding:6px 14px; border:1px solid var(--line); background:#fff; border-radius:6px; cursor:pointer; color:var(--ink); }
button:focus-visible { outline:3px solid var(--accent); outline-offset:1px; }
button.primary { background:var(--accent); color:#fff; border-color:var(--accent); }
main { max-width:900px; margin:0 auto; padding:16px 20px 80px; }
.note { font-size:14px; border-left:4px solid var(--accent); padding:6px 12px; background:#fff; margin:0 0 18px; }
h2 { font-size:16px; margin:28px 0 10px; border-bottom:2px solid var(--ink); padding-bottom:4px; }
.card { background:#fff; border:1px solid var(--line); border-radius:8px; padding:16px 18px; margin:0 0 18px; }
.card.done { border-left:6px solid var(--ok); }
.meta { font-size:14px; display:flex; gap:14px; flex-wrap:wrap; margin-bottom:8px; }
.meta b { font-weight:600; }
.ar { direction:rtl; text-align:right; font-family:"Geeza Pro","Noto Naskh Arabic","Amiri","Scheherazade New",serif; font-size:26px; line-height:2.1; padding:8px 12px; background:var(--paper); border-radius:6px; }
.ar mark, .ja mark { background:var(--mark); padding:0 3px; border-radius:3px; }
.ja { font-size:16px; margin:10px 0 2px; }
.phrase { font-size:14px; margin:0 0 10px; }
.src { font-size:12px; margin:0 0 10px; }
.choices { display:flex; gap:8px; flex-wrap:wrap; margin:8px 0; }
.choices button[aria-pressed="true"] { background:var(--ink); color:#fff; border-color:var(--ink); }
textarea { width:100%; font:inherit; padding:6px 8px; border:1px solid var(--line); border-radius:6px; min-height:2.6em; }
#out { width:100%; min-height:9em; font-family:ui-monospace,Menlo,monospace; font-size:13px; }
dialog { border:1px solid var(--line); border-radius:8px; max-width:720px; width:90%; }
</style></head><body>
<header><h1>__TITLE__</h1><span class="count" id="count"></span>
<button class="primary" id="copy">結果をコピー</button><span id="copied" role="status"></span></header>
<main>
<p class="note">各カードの黄色の語句について判定を選んでください。判定は選んだ時点でこのブラウザに保存されます（閉じても残ります）。
終わったら右上の「結果をコピー」を押し、Claude に貼り付けてください。貼られるのは番号・判定・所要時間・メモだけで、本文は含みません。<br>
日本語訳は __MODEL__ による機械訳です（人は見ていません）。判定の助けであって、根拠は原文です。</p>
<div id="cards"></div>
</main>
<dialog id="dlg"><p>下の文字列を Claude に貼り付けてください（クリップボードにも入れました）。</p><textarea id="out" readonly></textarea><p><button id="close">閉じる</button></p></dialog>
<script>
const DATA = __DATA__;
const KEY = 'aind-review-' + DATA.id;
let st = {}; try { st = JSON.parse(localStorage.getItem(KEY) || '{}'); } catch (e) { st = {}; }
const save = () => { try { localStorage.setItem(KEY, JSON.stringify(st)); } catch (e) {} };
const esc = s => s.replace(/[&<>]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
const cards = document.getElementById('cards');
let shown = {};
const io = new IntersectionObserver(es => es.forEach(en => { const n = en.target.dataset.n; if (en.isIntersecting) shown[n] = Date.now(); else if (shown[n]) { st[n] = st[n] || {}; st[n].sec = (st[n].sec || 0) + (Date.now() - shown[n]) / 1000; delete shown[n]; save(); } }), {threshold: 0.6});
function flush() { for (const n in shown) { st[n] = st[n] || {}; st[n].sec = (st[n].sec || 0) + (Date.now() - shown[n]) / 1000; shown[n] = Date.now(); } save(); }
function count() { const d = DATA.items.filter(it => (st[it.n] || {}).v).length; document.getElementById('count').textContent = '判定済み ' + d + ' / ' + DATA.items.length; }
for (const group of DATA.groups) {
  const h = document.createElement('h2'); h.textContent = group.title + '（' + DATA.items.filter(i => i.what === group.what).length + '件）'; cards.appendChild(h);
  for (const it of DATA.items.filter(i => i.what === group.what)) {
    const c = document.createElement('section'); c.className = 'card'; c.dataset.n = it.n;
    const ja = esc(it.ja || '（訳なし）').replace(/【/g, '<mark>').replace(/】/g, '</mark>');
    c.innerHTML = '<div class="meta"><span><b>' + it.n + '</b></span><span>伝記 ' + it.record + '</span>' +
      (it.what === 'missed' ? '<span>拾った付け手 ' + it.annotators + '人</span>' : '') +
      '<span>' + (it.other ? (it.what === 'extra' ? '付け手は同じ箇所を「' : 'モデルは同じ箇所を「') + esc(it.other) + '」として拾っている' : (it.what === 'extra' ? '付け手はこの箇所に何も記入していない' : 'モデルはこの箇所を何も拾っていない')) + '</span></div>' +
      '<div class="ar" lang="ar">' + (it.cut_l ? '… ' : '') + esc(it.before) + '<mark>' + esc(it.quote) + '</mark>' + esc(it.after) + (it.cut_r ? ' …' : '') + '</div>' +
      '<p class="ja">' + ja + '</p><p class="phrase">黄色の語句：' + esc(it.phrase || '—') + '</p>' +
      (it.gold_quotes ? '<p class="src">付け手の写し：<span lang="ar" dir="rtl">' + esc(it.gold_quotes) + '</span></p>' : '') +
      '<div class="choices" role="group" aria-label="判定"></div><textarea aria-label="メモ" placeholder="メモ（任意）"></textarea>';
    const box = c.querySelector('.choices');
    for (const ch of group.choices) {
      const b = document.createElement('button'); b.type = 'button'; b.textContent = ch;
      b.setAttribute('aria-pressed', String((st[it.n] || {}).v === ch));
      b.onclick = () => { st[it.n] = st[it.n] || {}; st[it.n].v = (st[it.n].v === ch ? '' : ch); st[it.n].at = new Date().toISOString();
        box.querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', String(x.textContent === st[it.n].v)));
        c.classList.toggle('done', !!st[it.n].v); save(); count(); };
      box.appendChild(b);
    }
    const ta = c.querySelector('textarea'); ta.value = (st[it.n] || {}).memo || '';
    ta.oninput = () => { st[it.n] = st[it.n] || {}; st[it.n].memo = ta.value; save(); };
    c.classList.toggle('done', !!(st[it.n] || {}).v);
    cards.appendChild(c); io.observe(c);
  }
}
count();
document.getElementById('copy').onclick = async () => {
  flush();
  const lines = ['# 判定 ' + DATA.id + '（訳：' + DATA.model + '）', '番号\\t伝記\\t区分\\t判定\\t表示秒\\tメモ'];
  for (const it of DATA.items) { const s = st[it.n] || {}; lines.push([it.n, it.record, it.what === 'extra' ? '余分' : '見落とし', s.v || '（未判定）', Math.round(s.sec || 0), (s.memo || '').replace(/\\s+/g, ' ')].join('\\t')); }
  const text = lines.join('\\n'); document.getElementById('out').value = text;
  try { await navigator.clipboard.writeText(text); document.getElementById('copied').textContent = 'コピーしました'; } catch (e) { document.getElementById('copied').textContent = ''; }
  document.getElementById('dlg').showModal();
};
document.getElementById('close').onclick = () => document.getElementById('dlg').close();
window.addEventListener('beforeunload', flush);
</script></body></html>
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--review', required=True); ap.add_argument('--inputs', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--run', default='H'); ap.add_argument('--kind', default='person')
    ap.add_argument('--provider', default='anthropic'); ap.add_argument('--model', default='claude-sonnet-5-5')
    ap.add_argument('--no-translate', action='store_true'); ap.add_argument('--options', default='{}')
    a = ap.parse_args()
    rows = [r for r in csv.DictReader(open(a.review, encoding='utf-8'), delimiter='\t') if r['run'] == a.run and r['kind'] == a.kind]
    if rows and 'start' not in rows[0]:
        sys.exit('review_local.tsv に位置の列がありません。先に採点をやり直してください（bash tools/extract/run_extract.sh）。')
    cache_path = os.path.splitext(a.out)[0] + '.translations.json'
    cache = json.load(open(cache_path, encoding='utf-8')) if os.path.exists(cache_path) else {}
    texts, items, models = {}, [], set()
    rows.sort(key=lambda r: (r['what'] != 'extra', r['record'], int(r['start'])))
    for n, r in enumerate(rows, 1):
        if r['record'] not in texts:
            t = json.load(open(os.path.join(a.inputs, r['record'] + '.json'), encoding='utf-8'))['text']
            texts[r['record']] = (t, norm_with_map(t)[1])
        t, mp = texts[r['record']]
        before, quote, after, cl, cr = context(t, mp, int(r['start']), int(r['end']))
        key = f"{r['record']}:{r['start']}:{r['end']}"
        if key not in cache and not a.no_translate:
            try:
                cache[key] = translate(a.provider, a.model, before, quote, after, cl, cr, json.loads(a.options))
            except Exception as e:                       # the viewer is still usable without one translation
                print(f'  {n}: 訳を作れませんでした（{type(e).__name__}: {str(e)[:120]}）', flush=True)
            json.dump(cache, open(cache_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        tr = cache.get(key, {})
        if tr.get('model'):
            models.add(tr['model'])
        items.append({'n': n, 'record': r['record'], 'what': r['what'], 'annotators': r['annotators'], 'before': before, 'quote': quote,
                      'after': after, 'cut_l': cl, 'cut_r': cr, 'ja': tr.get('ja', ''), 'phrase': tr.get('phrase', ''),
                      'other': '・'.join(KIND_JA.get(k, k) for k in r['overlapping_kinds_on_the_other_side'].split(',') if k),
                      'gold_quotes': r['quote'] if r['what'] == 'missed' else ''})
        print(f"  {n}/{len(rows)} {r['record']} {r['what']}", flush=True)
    model = '、'.join(sorted(models)) or '（訳なし）'
    title = f"抽出の判定：{a.run} の{KIND_JA.get(a.kind, a.kind)}"
    data = {'id': f"{a.run}-{a.kind}-{datetime.date.today().isoformat()}", 'model': model, 'items': items,
            'groups': [{'what': 'extra', 'title': 'モデルだけが拾った', 'choices': ['正しい（人が拾わなかっただけ）', '誤り（拾うべきでない）', '範囲がおかしい', '保留']},
                       {'what': 'missed', 'title': 'モデルが落とした', 'choices': ['拾うべきだった', '拾わなくてよい', '保留']}]}
    page = PAGE.replace('__TITLE__', html.escape(title)).replace('__MODEL__', html.escape(model)) \
               .replace('__DATA__', json.dumps(data, ensure_ascii=False).replace('</', '<\\/'))
    open(a.out, 'w', encoding='utf-8').write(page)
    print(f'{title}：{len(items)} 件、訳 {model} → {a.out}')


if __name__ == '__main__':
    main()
