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
