#!/bin/bash
# 抽出の試行（金の試行と同じ8伝記）を一度に走らせる。WK の Mac のターミナルで、試行の作業ツリーから実行する。
#   cd ~/Desktop/aind-trial && git fetch && git checkout extract-trial-20261218 && git pull && bash tools/extract/run_extract.sh
# API キーは環境変数（~/.zshrc）。終わった伝記は飛ばすので、途中で止まっても同じ命令でやり直せる。
# 様式の xlsx（3人分）は ~/aind_silver・~/Desktop・~/Downloads・~/Documents から名前で探す。場所が違うときは
#   FORM_WK=… FORM_A=… FORM_B=… bash tools/extract/run_extract.sh
# 出るもの：$X/runs/（モデルの回答。本文の語句を含むので Mac の外に出さない）、$X/scores/（表）、
#           $X/extract_scores.tgz（本文を含まない表だけ。これを Claude に渡す）。
set -u
X=${EXTRACT_DIR:-$HOME/aind_silver/extract_20261218}
E=tools/extract
W=${WORKERS:-4}
cd "$(dirname "$0")/../.." || exit 1
ROOTS=("$HOME/aind_silver" "$HOME/Desktop" "$HOME/Downloads" "$HOME/Documents" "$HOME/Library/CloudStorage")
find_form() { find "${ROOTS[@]}" -maxdepth 8 -name "$1" -not -name '~$*' -not -path '*/.Trash/*' 2>/dev/null | head -1; }
FORM_WK=${FORM_WK:-$(find_form 'AIND_gold10_form_*_wk.xlsx')}
FORM_A=${FORM_A:-$(find_form 'AIND_gold10_form_*_Ota.xlsx')}
FORM_B=${FORM_B:-$(find_form 'AIND_gold10_form_*_Ito.xlsx')}
echo "FORM_WK = ${FORM_WK:-(none)}"
echo "FORM_A  = ${FORM_A:-(none)}"
echo "FORM_B  = ${FORM_B:-(none)}"
if [ ! -f "$FORM_WK" ] || [ ! -f "$FORM_A" ] || [ ! -f "$FORM_B" ]; then
  echo "様式が3つそろいません。見つかった AIND_gold10_form のファイル:"
  find "${ROOTS[@]}" -maxdepth 8 -name 'AIND_gold10_form*' -not -name '~$*' 2>/dev/null
  echo "FORM_WK=... FORM_A=... FORM_B=... を前に付けて実行してください。"
  exit 1
fi
echo "=== 0. 様式が記入済みか（行数だけ）==="
python3 -I $E/list_forms.py "$FORM_WK" "$FORM_A" "$FORM_B" | tee /tmp/aind_forms_check.txt
if grep -q 'total 0$\|cannot read' /tmp/aind_forms_check.txt; then
  echo "記入のない（または読めない）様式があります。bash tools/extract/list_forms.sh で記入済みのコピーを探してください。"; exit 1
fi
mkdir -p "$X/inputs" "$X/runs" "$X/scores"
echo "=== 1. 入力（本文だけ）==="
python3 -I $E/make_input.py "$FORM_A" "$X/inputs" --sheets 1-8 || exit 1
echo "=== 2. 抽出（三社の低位と中位、道具なし、伝記1件につき1回）==="
run() { python3 $E/run_extract.py --provider "$1" --model "$2" --label "$3" --out "$X/runs/$3" --workers $W "$X"/inputs/*.json; }
run anthropic claude-haiku-5-5 H
run openai gpt-6-luna L
run google gemini-3.5-flash-lite G
run anthropic claude-sonnet-5-5 S
run openai gpt-6.2-sol V
run google gemini-3.8-flash F
if [ "${LOWTHINK:-0}" = 1 ]; then
  echo "=== 2b. 考える量を絞った設定（LOWTHINK=1）==="
  # 各社の文書（2026-12-25 に確認）：Haiku 5.5 は thinking を disabled にできる。Sonnet 5.5 は disabled 不可で between_tools。
  # GPT-6 Luna は reasoning.effort none。Sol は none 不可の版があるので low。Gemini 3.8 Flash は minimal 不可で low。
  # Flash-Lite は既定で考える分が0だったので走らせない。
  runo() { python3 $E/run_extract.py --provider "$1" --model "$2" --label "$3" --out "$X/runs/$3" --workers $W --options "$4" "$X"/inputs/*.json; }
  runo anthropic claude-haiku-5-5 H0 '{"thinking": {"type": "disabled"}}'
  runo openai gpt-6-luna L0 '{"reasoning": {"effort": "none"}}'
  runo anthropic claude-sonnet-5-5 S0 '{"thinking": {"type": "between_tools"}}'
  runo openai gpt-6.2-sol V0 '{"reasoning": {"effort": "low"}}'
  runo google gemini-3.8-flash F0 '{"thinkingConfig": {"thinkingLevel": "low"}}'
fi
if [ "${PROMPT2:-0}" = 1 ]; then
  echo "=== 2c. 直した指示文（0.2）で、考える分なしの低位2つ（PROMPT2=1）==="
  runo() { python3 $E/run_extract.py --provider "$1" --model "$2" --label "$3" --out "$X/runs/$3" --workers $W --options "$4" "$X"/inputs/*.json; }
  runo anthropic claude-haiku-5-5 H1 '{"thinking": {"type": "disabled"}}'
  runo openai gpt-6-luna L1 '{"reasoning": {"effort": "none"}}'
fi
if [ "${PROMPT3:-0}" = 1 ]; then
  echo "=== 2d. 指示文 0.3（WK の判定 2026-12-26 を反映）で、考える分なしの低位2つ（PROMPT3=1）==="
  runo() { python3 $E/run_extract.py --provider "$1" --model "$2" --label "$3" --out "$X/runs/$3" --workers $W --options "$4" "$X"/inputs/*.json; }
  runo anthropic claude-haiku-5-5 H3 '{"thinking": {"type": "disabled"}}'
  runo openai gpt-6-luna L3 '{"reasoning": {"effort": "none"}}'
fi
echo "=== 3. 採点 ==="
RUNS=""; for r in H L G S V F H0 L0 S0 V0 F0 H1 L1 H3 L3; do [ -d "$X/runs/$r" ] && RUNS="$RUNS --run $r=$X/runs/$r"; done
python3 -I $E/score_extract.py --inputs "$X/inputs" --out "$X/scores" --gold wk="$FORM_WK" --gold a="$FORM_A" --gold b="$FORM_B" $RUNS || exit 1
# 確認用の xlsx は、WK が判定を書き込むので、すでにあれば作り直さない
[ -f "$X/scores/review_H_person.xlsx" ] || python3 -I $E/make_review_sheet.py "$X/scores/review_local.tsv" "$X/scores/review_H_person.xlsx" --run H --kind person
echo "=== 4. 受け渡し（本文を含まない表だけ）==="
tar czf "$X/extract_scores.tgz" -C "$X/scores" scores.tsv per_record.tsv humans.tsv kinds.tsv cost.tsv relations.tsv
echo "できたもの: $X/extract_scores.tgz"
echo "見落とし・余分の一覧（語句つき、WK 用）: $X/scores/review_local.tsv"
echo "Haiku の人物の確認用（判定を書き込む xlsx）: open \"$X/scores/review_H_person.xlsx\""
