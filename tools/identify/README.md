# tools/identify — 同定の道具（設計書 第5版 第4.2節）

モデルが同定のときに使う検索の道具。結果はレコードに書き戻さない。

| 道具（4.2節） | コマンド |
|---|---|
| 1 名前の検索 | `idtool.py search "الشرف المناوي"` |
| 2 系譜のずらし | `idtool.py genealogy AIND-D06528 father`（father, son, brother, grandfather, paternal_uncle, cousin, siblings_child など） |
| 3 逆引き | `idtool.py reverse AIND-D04627`（XMLの参照、本文中の「ابن X」形の言及） |
| 4 隣接する伝記 | `idtool.py neighbours AIND-D06501 -n 2` |
| 5 伝記の閲覧 | `idtool.py read AIND-D06501` |
| 6 典拠表の検索 | `idtool.py authority "ابن الجزري"`（TMP-P と Wikidata の人物。`--all` で伝記のある人物の別名も引く。典拠表の注記も返す。読み先は main の `authority/persons_registry.tsv`） |
| 全文の検索（2026-11-29 追加） | `idtool.py text "بابن حسان" ["二つ目の語句" …]`（すべての語句を本文に含む項。通称が見出しの外にしか出ない人物を探す。指針 6.3 の `text`） |
| 事前検索（1＋2＋「الذي قبله」） | `idtool.py search "أخو الذي قبله" --record AIND-D06501 [--kind brother]` |

出力は1行1件の JSON。`features AIND-Dxxxxx` で、見出しから取り出した名前要素を確認できる。転送の見出し・統合済みの番号は、結果に `status` と `target`（転送先・統合先）が付く（2026-11-29 追加）。

## 指針と指示文（2026-11-29）

- **指針（正本、英語）**：`docs/guidelines/identification.md`。判定の種類、証拠の基準、検索の手順、サハーウィーの言い回しの読み方、回答の形式、検証の手順。
- **指示文（指針の抜粋）**：`tools/identify/prompts/`

| ファイル | 中身 |
|---|---|
| `identify.system.md` | 同定の指示文（三社共通）。`{{MAX_CALLS}}` に追加の検索の上限、`{{CONVENTIONS}}` に `conventions.md` を入れる |
| `identify.user.template.md` | 1伝ごとの入力の形（見出し、前後の見出し、言及に印を付けた本文、言及の一覧、事前検索の結果、逆引き） |
| `conventions.md` | 取り決め集。読んだだけでは決まらない呼び名についての裁定（ابن فهد の振り分け、同名の人物など）。裁定が増えたらここに足す |
| `tools.json` | 道具の定義（三社の関数呼び出しの形式に変換する元）。`search_names`→`search`、`search_text`→`text`、`authority` の `include_entries`→`--all`、`kin`→`--kind` |
| `output.schema.json` | 回答の形式（JSON Schema）。採点スクリプトはこの形を読む |
| `verify_choice.system.md`・`verify_choice.user.template.md`・`verify_choice.schema.json` | 検証（主担当が「同定」とした言及）。結論を隠して候補から選ばせる。使える道具は `read` と `neighbours` だけ |

主担当が「見つからない」「対象外」とした言及の検証は、`identify.system.md` をそのまま使って検証役に探し直させる（設計書 4.4節）。

指示文の例には、試行の10伝（`AIND_gold10_form`）の本文を使っていない。指針と指示文を書いたとき（2026-11-29）にも、10伝は見出しのほかは読んでいない（取り決め集の語が10伝に出るかどうかだけを機械で確かめた）。この README の例も10伝以外に替えた。

## 試行の実行と採点（2026-11-29、`tools/identify/trial/`）

設計書 第5版 第7節の手順を、次の順に動かす。作業用のファイル（入力、実行結果、裁定の票）は repo の外か `docs/_work/` に置く。

| 手順 | コマンド | 出るもの |
|---|---|---|
| 1 入力を作る | `make_input.py from-gold 正解の様式.xlsx inputs/` | 伝記ごとの入力（言及に印を付けた本文、言及の一覧、事前検索、逆引き）。様式の「人物」の行が言及 `m<行>` になる。本文に見つからなかった語句は NOT MARKED と出る |
| 2 中身を見る | `run_identify.py --dry-run inputs/AIND-D….json` | モデルに渡す指示文と入力の全文（何も呼ばない） |
| 3 同定を走らせる | `run_identify.py --provider anthropic --model モデル名 --label A --out runs/A inputs/*.json` | 伝記ごとの結果（回答、スキーマ検査の結果、道具の呼び出しの記録、トークン数、秒数、来歴）。`--provider` は anthropic・openai・google。API キーは環境変数 `ANTHROPIC_API_KEY`・`OPENAI_API_KEY`・`GEMINI_API_KEY` |
| 4 裁定の票を作る | `adjudication.py --inputs inputs --run A=runs/A --run B=runs/B --run C=runs/C --baseline runs/current --rate 0.3333 --seed 数 --out adjudication` | `adjudication.tsv`（社名を伏せ、選択肢の順を混ぜた票）、`.key.json`（どの社がどの選択肢か。裁定者には渡さない）、`.population.json`（全言及の層と重み） |
| 5 採点する | `score.py --inputs inputs --run … --baseline runs/current --adjudication adjudication --close 2` | 測定項目の表、現行工程との足切り、主担当・検証役の順（設計書 7.5） |

決まりごと：

- **道具の呼び出しの上限**は `--max-calls`（既定 8）× 言及の数を、伝記ごとに数える。使い切ると道具は「上限に達した、いまの証拠で答えよ」と返す。
- **回答の検査**：スキーマ、言及の過不足、そして「答えに出てくる番号が、この実行で道具が返したもの（か取り決め集にあるもの）か」。問題があれば一度だけ直させる。直らなければ `problems` に残る。
- **裁定の票**：四者（三社＋現行工程）の結論が割れた言及は全件、そろった言及は `--rate` の確率で抜き取る。`--rate` と `--seed` は結果を見る前に研究代表者が決める。裁定者は、正しい選択肢の番号を `choose` に書くか、`truth_verdict`・`truth_id` に書く。
- **採点**：裁定のない言及は数えない。抜き取ったそろいの言及は 1/rate 倍に数える。現行工程との比較は、現行工程が拾った言及だけで行う。`--close` は「差が小さい」の基準で、これも先に決める。
- **現行工程の結果**（`runs/current/`）は、伝記ごとに `{"record": …, "results": [{"mention": "m3", "verdict": "identified", "id": "AIND-D…"}, …]}` の形で、現行工程が拾った言及の分だけ置く。現行工程の XML を正解の言及に対応づける作業はまだ手作業。
- 伝記の途中でサービスが失敗した場合は、失敗として結果に残り、採点の分母に入る。やり直すときは `--redo`。

**試行（10伝）の設定：結果を見る前に固定するもの**

| 項目 | 値 | 決めた日 |
|---|---|---|
| 抜き取りの乱数の種（`--seed`） | 65 | WK 2026-11-29 |
| 抜き取りの率（`--rate`） | 3分の1（`--rate 0.3333333`。抜き取った言及は3倍に数える） | WK 2026-11-29 |
| 「差が小さい」の基準（`--close`） | 2件以内（`--close 2`。誤結合・見落としの件数の差） | WK 2026-11-29 |

裁定の票は、三社の実行がすべて終わってから一度だけ作る。入力の言及が変わって作り直すときは、理由を記録し、同じ種のまま作り直す。

確かめ方：`python3 tools/identify/trial/test_flow.py`。筋書きどおりに答える模擬のモデルで、入力づくりから採点までを通す（通信なし）。

三社の実物の API は、2026-12-04 以降の銀の組と金の試行で呼んでいる。`providers.py` の呼び出しの形は、2026-11-29 に各社の文書で確かめた：Anthropic は Messages API、OpenAI は Responses API（新しいモデルは道具の呼び出しにこちらが要る）、Google は generateContent（道具の呼び出しでは thought signature を返し続ける必要があるので、モデルの返答をそのまま履歴に戻している）。新しいモデルを使うときは、最初の1伝を `--dry-run` のあと1社ずつ試し、エラーが出たらそこで直す。

**段を組む実行・検証・現行工程の対応づけ（2026-12-08 追加）**

| 手順 | コマンド | 出るもの |
|---|---|---|
| 低位2つの一致しなかった言及を取り出す | `cascade.py open --inputs inputs --low H=runs/H --low L=runs/L --out inputs_open` | 割れた言及だけを残した入力（印もその言及だけ）。一致の定め方は銀の組と同じ（同じ本伝、または両方が not_found／out_of_scope） |
| 上の段を走らせる | `run_identify.py --provider … --model … --label S --out runs/S inputs_open/*.json` | 割れた言及への回答 |
| 一つの実行にまとめる | `cascade.py merge --inputs inputs --low H=runs/H --low L=runs/L --upper runs/S --label "H+L>S" --out runs/HL_S` | 一致した言及は低位の回答、割れた言及は上の段の回答。トークン数と秒数は三つの実行の合計。`adjudication.py`・`score.py` にそのまま渡せる |
| 検証の入力を作る | `verify_choice.py make --inputs inputs --run HLS=runs/HL_S --out verify/HLS [--top 5]` | 「同定」とした言及ごとに、結論を伏せて候補を混ぜた入力（`choice/`）。「見つからない」「対象外」の言及は探し直し用の入力（`renew/`）。答え合わせの鍵は `key.json`（検証役には渡さない） |
| 検証を走らせる | `verify_choice.py run --provider … --model … --out verify/HLS/runs/V verify/HLS/choice/*.json`（探し直しは `run_identify.py … verify/HLS/renew/*.json`） | 検証役の選択。道具は `read` と `neighbours` だけ。候補にない番号を選んだら一度だけ直させる |
| 一致を見る | `verify_choice.py compare --dir verify/HLS --vrun verify/HLS/runs/V [--renew runs/V_renew]` | `agreement.tsv`（主担当と検証役の答え、一致したか）。一致しないものは WK へ |
| 現行工程の結果を作る | `align_current.py --inputs inputs --xml 現行工程のXMLのフォルダ --out runs/current` | 現行工程の XML の relation・event の語句を言及に対応づけ、`runs/current/` の形で書く。AIND-D は identified（転送・統合は先へ）、NEEDID は undetermined、仮番号・Wikidata は not_found（対象外の一覧にあれば out_of_scope）。判断はすべて `align_report.tsv` に1行ずつ出るので、採点の前に人が見る |

確かめ方：`python3 tools/identify/trial/test_cascade_verify.py`（模擬のモデル、通信なし。試行の10伝は使わない）。

金の正解の様式（xlsx）は 2026-12-14 に受け取り、付け手の記入を突き合わせてから `make_input.py from-mentions` で入力を作った（`gold/README.md`）。`make_input.py from-gold` は、1行目に ID、2行目に本文、3行目に列名という形（`make_input.py` の冒頭の説明）の様式を直接読むためのもの。段を組む実行・検証・対応づけは、入力（`inputs/*.json`）の形にしか依らない。

まだないもの：費用の円換算（トークン数までは出る。ドルは `silver.py score` と `cascade.usd()`）。


## 名前の扱い（検索用だけ）

- 正規化：OpenITI の normalize_ara_light（`tools/viewer/to_v01.py` と同じ）に、母音記号・タトウィール・ター・マルブータ（ة→ه）・五名詞（أبي→أبو）を加えたもの。
- 見出しから、ism（I）、父（F）、祖父（G）、それより上（P）、ラカブ（L：`الشرف` と `شرف الدين` を同じ語幹に）、祖先のラカブ（FL：`بن الشرف`）、クンヤ（K）、ニスバ（N）、通称（A：`ويعرف بابن X`）を取り出す。
- 系譜（nasab）は本文の順。`بن الكمال أبي الفضل محمد` はラカブとクンヤを飛ばして `محمد` を取る。ラカブしかない祖先は `L:شرف` と書く。
- 見出しの名前の範囲は、最初の「،」「.」か「ولد」「مات」などの語まで。

## 精度（2026-11-25）

`eval_candidates.py` で測る。正解は `Individuals/` の校閲済みの関係のうち、相手が他の AIND-D で、`<desc>` にアラビア語があるもの（2,003伝、3,782件）。`<desc>` を検索語にした。

| | n | 1位 | 5位以内 | 20位以内 | 100位以内 |
|---|---|---|---|---|---|
| 事前検索、`<desc>` が名前の語句 | 3,034 | 54.0% | 70.3% | 80.3% | 87.8% |
| 　うち親族 | 1,980 | 59.8% | 73.1% | 81.3% | 88.3% |
| 　うち親族以外 | 1,054 | 43.0% | 65.0% | 78.5% | 86.8% |
| 名前の検索だけ、名前の語句 | 3,034 | 41.7% | 58.2% | 69.7% | 79.8% |
| `<desc>` が「أخذ \| الأخذ」型のラベル | 748 | 1.6% | 5.3% | 7.1% | 8.3% |

注意：

- 2026-11-24 の粗い試作（1位 9.6%、100位以内 63.1%、3,365件）とは、件数の数え方が違う（今回は記録・相手・語句の組で重複を除いた）。
- 親族の事前検索では、関係の種類（father, brother …）を正解のレコードから与えている。本番では抽出の段階の出力を使う。
- 親族の語に名前が付いている言及（「والد الشهاب أحمد الماضي」）で、系譜のずらしと名前の一致を掛け合わせていない。AIND-D08057 の子（AIND-D01411）は事前検索の上位に出ず、系譜の全体で引き直すと1位に出る（2026-11-29 の試し読み）。順位付けの改良の候補。
- 規則は同じ正解を見ながら調整したので、数値はやや甘い。別の伝記で測り直す必要がある（試行の10伝のうち8伝は、2026-12-26 から調整用。WK 裁定）。
- ラベル型の `<desc>` は名前を含まないので、この方法では測れない（本番では本文の語句を渡す）。
- 測定項目11（事前の検索の時点で正解が候補に入っていた割合）は、試行ではこのスクリプトの事前検索で測る。

## 対象外の一覧

`authority/out_of_scope.tsv`。本伝がないと見込まれる人物（800年以前の没など）を、典拠表の番号で並べたもの。列は
`id`・`name_ar`・`ground`・`death_ah`・`death_ce`・`death_source`・`match_forms`・`status`・`note`。

- 使われるのは `status` が `approved` の行だけ。初版（2026-11-29、40行）はすべて `proposed` で、WK の裁定を待っている。
- `match_forms` は「言及の語句全体がこの形と一致したら、入力に『対象外の一覧にある』と印を付ける」ための形。
  本伝のある人物も同じ形で呼ばれる場合（«الحجار»、«المزي»、«زينب ابنة الكمال» など）は空にしてある。
  空の行は、`authority` の検索結果に `out_of_scope_list` として出るだけで、入力には印が付かない。
- `death_source` が `memory, to be verified` の年は記憶によるもので、確認が済むまで承認しない。
- 整合は `tools/authority/build_authority.py check` が見る（番号が典拠表にあって active か、年が 800 以下か、形が一語でないか、記憶による年の行が `approved` になっていないか）。
- 初版の作り方と、入れなかったものは `docs/accuracy/out_of_scope_20261129/README.md`。


## 全件実行の組み方（WK 裁定 2026-12-17、金の試行の結果から）

- 低位2つ（claude-haiku-5-5・gpt-6-luna）の答えが一致した言及は、その答えを採る。割れた言及だけを上の段に回す。**上の段は claude-sonnet-5-5**（金の試行で誤同定0。Flash との差は69言及中1で、決め手は誤同定の少なさ）。
- 検証（gpt-6.2-sol）は省かない。とくに、**低位2つがどちらも「見つからない」「対象外」と答えて一致した言及も、必ず探し直し（`verify_choice.py make` の `renew/`）に回す**。金の試行では、この型の見落とし（AIND-D10588 m3）を探し直しだけが拾った。
- 費用（金の試行、実測）：この組み方で1言及あたり約0.036ドル（うち検証が約0.025ドル、7割弱）。試行の全体は4.80ドル／74言及で、これは上の段の二本（Sonnet・Flash）と両方の検証を合わせた額（うち検証が7割強）。単価は 2026-12-18 に三社の公式ページと照合した（確かめられなかった点は `trial/prices.json` の注記）。
- 記録：Project「同定の費用と精度の検証_記録帳_ブログ用_8」第14節。
