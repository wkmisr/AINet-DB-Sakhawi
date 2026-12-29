# tools/pipeline — 抽出から同定までを通しで走らせる（はじめの100件）

設計書 第5版の段階1（抽出）と段階2（同定）を、伝記の一覧に対して続けて走らせるためのつなぎ。2026-12-26 作成（Claude Fable 5.2）。
YAML＋mARkdown への組み立て、人物以外の ID 付け、WK の確認画面はまだない（Project「W_はじめの100件_つなぎの確認と計画_20261226」）。

| ファイル | 中身 |
|---|---|
| `lists/first100_B174.txt` | はじめの100件。XML_Barzakh の B174 の束（B174〜B178、各20件）の伝記の番号。2026-12-26 に Google ドライブで確認。コーパスの記号は `$` 86、`$$$`（転送）14 |
| `lists/compare10_processed.txt` | 処理済み（XML あり、転送でない）の伝記10件。既存データとの食い違いの量を見るために同じ道具で流す。語数が100件の四分位（14〜39語）に入るものから乱数（種65）で選んだ。金の試行の伝記は除いた |
| `make_inputs.py` | 一覧の伝記の本文をコーパスから取り出す（同定の段が読むのと同じ文字列）。転送の項（`$$$`）は抽出に回さず `references.tsv` に分ける |
| `extract_to_mentions.py` | 抽出の回答の人物の項目を、同定の入力（言及 m<項目の番号>）に直す。語句は本文どおりの形に戻し、同じ語の何回目かと、関係から読める役割を添える。一人称（AIND-D07578 に固定）、本文にない語句、印を付けられない語句は同定に回さず `set_aside.tsv` に書く |
| `link_entities.py` | 抽出した地名・施設・官職・著作を典拠表の番号に結ぶ。モデルは使わない。順に、(1) 典拠表の見出し・別名との一致、(2) 校閲済みのレコードが実際に使っている語形（`lexicon.tsv`）との一致、(3) 官職だけ、先頭の語での一致（«حجوبية حلب»→حاجب、残りは地名として試す）。(3) と、根拠が1例だけのもの、番号が割れるものには、人が見る印（`check`）を付ける。新しい番号は発行しない |
| `make_lexicon.py`・`lexicon.tsv` | 校閲済みのレコード（`trial/yaml-markdown` の `data_v01`、c3e307f0、4,295件）から、官職・地名・施設の「本文の語形と番号」の組を数えた表。レコードが増えたら作り直す |
| `resolve_entities.py`・`prompts/entities.system.md` | 辞書で決まらなかった項目と、辞書が要確認とした項目を、モデルに判断させる（WK 2026-12-26：官職と地名にモデルの推論を入れる）。典拠表の有効な行（地名・施設・官職・著作、約1,370行）を指示文に入れ、「どの行か／表にない／そもそも地名・官職ではない」を答えさせる。官職が場所つきなら場所の番号も答えさせる。モデルが決めたものにはすべて人が見る印を付ける |
| `run_entities.sh` | 辞書 → モデル（claude-sonnet-5-5 を採用、claude-haiku-5-5 を比較用に）→ まとめ。`run_batch.sh` のあとに WK の Mac で実行 |
| `run_batch.sh` | 入力 → 抽出 → 同定（低位2つ → 割れた言及だけ上の段 → 検証）を一度に走らせる。WK の Mac で実行 |
| `test_pipeline.py` | 通信なしの試験（作り物の本文と回答） |

## 走らせ方（WK の Mac）

```
cd ~/Desktop/aind-trial && git fetch && git checkout extract-trial-20261218 && git pull
bash tools/pipeline/run_batch.sh first100_B174
bash tools/pipeline/run_batch.sh compare10_processed
bash tools/pipeline/run_entities.sh first100_B174
bash tools/pipeline/run_entities.sh compare10_processed
```

結果は `~/aind_silver/batch_<一覧の名前>/`。本文の語句を含むので Mac の外に出さず、リポジトリにも入れない。

## 試行との違い・分かっている弱点

- 同定に逆引きの一覧を渡す（金・銀の試行では採点のために外していた）。
- 語句の位置は `tools/extract/locate.py` の決まり（前の項目の始まり以降で最初の出現）で決める。前の項目の頭と同じ語がもっと後ろにもう一度出るとき、後ろの出現に当たらない。
- 転送の項（14件）の転送先は、この道具では決めない。

## Records in aind-yaml 0.1 and mARkdown (added 2026-12-26)

`assemble.py BATCH_DIR OUT_DIR --verdicts … --entity-verdicts … --overrides … --translations …` puts the
results of a batch together: one `meta/<id>.yml` and one `text/<id>.md` for each biography, a heading-only
record for each reference (`$$$`), and `report.tsv` (what became of every person, office, place, work and
institution item). What a person decided (the verdict files and the overrides) wins over the machine.
`check_records.py OUT_DIR --main REPO_ROOT --batch BATCH_DIR` checks the output: the text comes back when the
tags are taken out, every tag has a mention and the other way round, every pointer resolves, every number is an
active row of the registries.

- A mention keeps the number of the extraction item (`m7` is item 7).
- A person mention without a number becomes a local person (`persons[]`, `<id>#p1`) with `status`
  `not_found` or `undetermined`. Mentions the identification or a reviewer called no person, or out of scope,
  are left out and listed under `notes` (`type: left_out`).
- Items the linking step called "not an entity" (a nisba taken for a place and the like) are left out.
- Not produced: the elements of the name in the heading, `name_only`, English translations, the entry number
  at the head of the text.
- Two additions to docs/schema/aind-yaml-0.1.md that are not agreed yet: the tag letter `B` and the mention
  kind `work`; the key `holder` of a state held by someone other than the subject.

Files of the first batch: `lists/first100_B174_person_verdicts.json` (WK's 54 verdicts of 2026-12-26, as saved
by the review page), `lists/first100_B174_overrides.json` (narrower spans, turned relations and notes that came
out of that review).

`review_entities/` is the page on which the numbers of offices, places, works and institutions are checked:
`build_rows.py BATCH_DIR authority/entities_registry.tsv rows.json` makes its data; `index.html` shows one line
per item, the reviewer marks the wrong ones and confirms the rest of a section at once.

`review_relations/` is the same kind of page for the relations between persons (and the sources): `build_rows.py
OUT_DIR authority/persons_registry.tsv rows.json` reads the records assemble.py wrote; each line reads "A is the
<type> of B"; the reviewer turns a relation round, changes its type or strikes it, and confirms the rest of a
section at once. Relations the extraction missed do not appear on it.

## 関係の検証（2026-12-26 追加）

抽出のモデルが付けた関係を、別の会社のモデル（gpt-6.2-sol）に本文と突き合わせて確かめさせ、人が見る件数を減らす。

1. `review_relations/build_rows.py` が、組んだレコードから関係の一覧（`lists/<束>_relation_claims.json`）を作る。
2. `bash tools/pipeline/run_relations.sh <束>`（WK の Mac）：`verify_relations.py run` が伝記ごとに検証し、`merge` が一覧に検証の結果と組（`grp`）を付ける。
   - 組 0：人が見る。検証が同意しなかった・答えが使えなかった・抽出が自信なしとした・誤りやすい型（親族の語が重なる、被伝者以外どうしの関係、本文の位置が決まらない）。
   - 組 1：二つが一致した分からの抜き取り（既定 10%。キーのハッシュで決めるので毎回同じ）。
   - 組 2：二つが一致した分。人には回さない。人物の確認のときに人が決めた関係もここに入る。
3. 結果の `rows.json` を確認画面（`review_relations/index.html`）に載せると、組ごとに並ぶ。組のない一覧を載せれば、これまでどおり種類ごとに並ぶ。

この振り分けは WK が口頭で了承した案（2026-12-26）で、抜き取りの割合と「誤りやすい型」の範囲は、最初の束の結果を見て決め直す。

## 役職・地名の判定の反映（2026-12-27 追加）

`assemble.py` に `--entity-verdicts lists/<束>_entity_verdicts.json`（画面で付けた判定そのまま）と `--entity-overrides lists/<束>_entity_overrides.json`（判定のメモから起こした直し）を渡す。直しの鍵は `<伝記>.m<項目>` で、`quote`（タグの範囲）・`ref`・`cert`・`place`・`kind`（種類の変更）・`of`／`role`（没地・埋葬地・「間」）・`parts`（二つの町に分ける）・`type`・`persons`・`groups`・`orgs`・`note` を書ける。

書式への追加（独立校閲の対象）：官職の `persons[]` の `role: served`（仕えた相手）、`groups[]` の `role: led`（率いた部族・部隊）、`type: rank`（軍人の位。典拠表の分類「軍人の位」の行は自動で付く）、`places[]` の `role: between`。ほかに、以前からの追加が `holder` と著作のタグ `B`。

はじめの100件の直しは、典拠表の PR #155 で足す番号（TMP-O-00411〜00417、TMP-L-00423〜00427）を使う。#155 のマージ前は、そのブランチの典拠表を `--registry` に渡す。

### 案つきの確認（2026-12-27）

`verify_relations.py merge --proposals lists/<束>_relation_proposals.json` を渡すと、人が見る行に直しの案（`decision`・`type`・`flip`・`note`）が付き、画面では「案のとおり」で採れる。案は Claude が本文と既存データの例を読んで書く。`changed: true` は、検証のあとでデータを直した行（検証の答えは古いので出さない）。はじめの100件の検証の結果は `lists/first100_B174_relations_check/`。

語り手の印（`who: narrator`）は、一人称の語（«مني»・«لي»・«لقيته» など）に付いたときだけ効く。名前に付いた印を信じると、サハーウィーの番号が人の確認なしに入る（はじめの100件で3件あった）。

## 見出しの系譜から立てる父

- 見出しが «هاشم بن قاسم بن خليفة» の形なら、父の関係を規則で立てる（`assemble.py` の `father_chain`、`trigger: rule`）。モデルは使わない。父の本伝の番号は、確かなときだけ直しの一覧（`father: {ref}`）で与える。
- **父の名が本文にない人（マムルークなど）には、父の関係を立てない**（WK 裁定 2026-12-27）。旧方式の XML では「名の分からない父」（`#NEEDID`）を立てている（WK 裁定 2026-10-21）。旧データの分は残し、集計や新旧の比較のときに除く。

## 次の試行の伝記

`lists/next25_by_length.txt`：長さで層に分け、乱数で選んだ25件（`pick_sample.py`、種 20261227）。索引の行、転送、処理済み、試行と指示文の例に使った伝記は除いた。

## 長さ別の25件（next25_by_length）を当てる

WK が一ページの画面で確認したのは22件（`lists/next25_by_length_confirmed22.txt`。D03761・D04954・D07384 は未確認で、当てない）。画面の答えは `lists/next25_by_length_life_answers.json`（そのまま）、そこから起こした判定が `_person_verdicts.json`・`_relation_verdicts.json`、メモと見直しから起こした直しが `_overrides.json`。組み立ては `assemble.py … --only lists/next25_by_length_confirmed22.txt`。画面で関係の番号を見せたあとに言及を外すときは、`drop`・`skip` ではなく `leave_out` を使う（番号がずれない）。

## 処理済みの20件で新旧を比べる（compare20_processed）

旧方式で新しく20件を作る案はやめ、旧方式で完成している伝記を新方式の機械にかけて比べる（WK 2026-12-28）。`lists/compare20_processed.txt` は400字未満10・400〜1,499字10、乱数（`pick_processed.py`、種 20261228）。金・銀の試行、前の比較用10件、指示文などに引いた伝記は除いた。`lists/<一覧>.blind` があると、`run_batch.sh`・`run_entities.sh` はその伝記の XML（逆引き）、その伝記を名指しする典拠表の注記、辞書の用例を伏せる（`AIND_HIDE`・`AIND_LEXICON`）。残る手がかり：その伝記のために作った典拠表の行そのものは残っている。前の比較用10件は、逆引きを伏せずに走らせた。

## だれに本文を読ませるか（run_readers.sh、2026-12-29）

処理済みの20件の比較で、Haiku が一度読むだけの抽出は拾い落としが多かった（正しい関係 44/58、旧方式 56/58）。旧方式にあった「強いモデルが全文を読み直す段」を入れるため、同じ20件を四通りで読ませて比べる：Opus 5.6 だけ（O）、Fable 5.2 だけ（F）、Haiku の下書きを Fable が読み直す（HF）、Opus の下書きを Fable が読み直す（OF）。読み直しは `run_extract.py --review`（指示文は `prompts/review.system.md` を足したもの。どの関係にも入っていない人物を、道具が下書きから挙げて渡す）。

他社のモデルも同じ20件で比べる（`run_readers_others.sh`、WK の問い 2026-12-29）：Gemini 4 Carbon（K）、Gemini 3.8 Flash（G）、GPT-6.2 Sol（S）、Gemini 4 Carbon の下書きを Fable が読み直す（KF）。

結果（W が58本で数えた。抽出だけ）：Opus 一人読みは、Haiku の誤り14（拾い落とし9・種類や向き4・相手1）が一つも残らず、本文にない関係も出さなかった。Fable 一人読みと二段の読み直し（HF・OF・KF）はそれを上回らず、時間は二倍。Gemini 4 Carbon と GPT-6.2 Sol は «وقرأ على»（私に）と «ابن أخي الفخر» を落とすか取り違えた。そこで、**読み手は Opus 5.6、二人目の読み手は Gemini 4 Carbon（独立に読ませ、食い違いだけを人に回す）** を候補とし、`run_confirm.sh` で確かめる（`READER=O`。結果は `batch_名前_O`）。confirm24_processed は `pick_processed.py SILVER_IDS second` で選んだ未使用の24件。

## 本番（WK 2026-12-29、新方式への切り替え）

`run_production.sh prod_NNN`。束は `pick_next.py` で本の順に200件ずつ。二人の読み手と、同定の主・検証が食い違った分は `judge.py`（Fable 5.2）が裁く。人物は三者のうち二つが一致すれば決まり、残りと「決まりの問い」だけを WK に回す。関係は食い違いのない伝記も読ませる（二人とも落としたものを拾うため）。最初の束は R（Fable、別セッション）が独立に校閲する。
誤りの率は、伊藤さん・太田さんが答えを見る前に読んだ抜き取りで測る（5件ずつ）。

費用を抑える決まり（`SPARE=1`、`run_production.sh` の既定。2026-12-29、prod_001 の実績から）：低い段の二つが同じ人を答えた1,008言及のうち、検証と三つ目の判定で答えが変わったのは3、決まらなくなったのは7。変わった3はすべて裸の «ابن فلان» だったので、それは必ず検証し、残りは1割だけ抜き取る。三つ目の判定は減らさない：検証役が「決められない」とした型でも、Fable は別人への付け違いを2件（D00156・D00213）、ほかが見つけなかった本伝を4件（D00030・D00151・D00190・D00230。うち確かなもの2）見つけた（WK 裁定 2026-12-29：費用をかけても回す）。

## 本番の束の仕上げ（2026-12-29、prod_001 から）

`finish_batch.sh BATCH_DIR prod_NNN OUT_DIR REPO_ROOT`（モデルは呼ばない）：

1. `judge.py settle`：人物の判定を当てた `identify/runs/HL_S_J` を作る。三者のうち二つが一致しないものは番号なし。W が本文を読んで決めたものは `lists/prod_NNN_fixes.json` の `persons` に、根拠つきで書く。
2. `apply_judge.py`：関係の判定を当てた `extract/J` を作る。判定に従わなかったところ（`skip`）、決まりによって外したもの（`delete`）・型を変えたもの（`retype`）も、理由つきで同じファイルに書く。
3. `assemble.py --label J --run HL_S_J` と `check_records.py`。
4. `check_logic.py`：親子が両向き、父が二人、師が弟子の生まれる前に没した、などの矛盾を挙げる。prod_001 では、検証もすり抜けた1件（D00168、息子に祖父の番号）を見つけた。原因は、息子の名の印が系譜の中の祖父の語に当たっていたこと。低い段の二つは一致しておらず、上のモデルと検証役がそろって誤った。

WK 裁定（2026-12-29）：称賛の詩（«امتدح شيخنا»）は、哀悼の詩にそろえて `other` の関係とする。ほかの決まりとあわせて、抽出の指示文 0.6 の「Settled cases」に入れた。

### 校閲（R #162）を受けて足したもの（2026-12-29）

- `lists/prod_NNN_review.json`：校閲の結果と、W が本文で確かめて直したもの。`finish_batch.sh` が `assemble.py --review` に渡す。
- `extract_to_mentions.py`：「إبراهيم بن أحمد … والد أحمد الآتي」のように、系譜の祖先と同じ名の人は、親族語のあとの語に当てる（D00043・D00049・D00168・D00184）。
- `check_logic.py`：「同じ語・別の答え」と、「الآتي」と言われたのに番号のない人を挙げる。
- `registry_candidates.py`：番号なしの人と同じ語の行が典拠表にあるものを挙げる。機械では付けない。校閲が挙げた57のうち3つは別人だった（D00298 «القلانسي» は7世紀の人、D00229 «ابن القارى»・«محمد بن العجمي» は同名の別人）。
- 見出しの切れ目（`heading_of`）と、規則の父（«بك»、«بن المكرم برهان الدين»）を直した。
