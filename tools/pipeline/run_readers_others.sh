#!/bin/bash
# run_readers.sh（Claude の四通り）と同じ伝記を、他社のモデルにも読ませる。抽出だけ。WK の Mac で実行する。
#   bash tools/pipeline/run_readers_others.sh compare20_processed
#   K = Gemini 4 Carbon   G = Gemini 3.8 Flash（同定の試行で中位の中の最高点）   S = GPT-6.2 Sol
#   KF = Gemini 4 Carbon の下書きを Fable 5.2 が読み直す（会社をまたぐ二段）
# 終わった伝記は飛ばすので、同じ命令でやり直せる。
set -u
NAME=${1:?usage: run_readers_others.sh LIST_NAME}
cd "$(dirname "$0")/../.." || exit 1
O=${OUT_DIR:-$HOME/aind_silver/batch_$NAME}; X=$O/extract; E=tools/extract/run_extract.py; W=${WORKERS:-6}
[ -d "$O/inputs" ] || { echo "先に run_all.sh $NAME を走らせてください（$O/inputs がありません）。"; exit 1; }
START=$(date +%s); mkdir -p "$X"
read_() { python3 $E --provider "$1" --model "$2" --label "$3" --out "$X/$3" --workers "$W" "${@:4}" "$O"/inputs/*.json > "$X/$3.log" 2>&1; echo "$3 終わり"; }
echo "三つを同時に走らせます。終わった順に表示します。"
( read_ google gemini-4-carbon K; read_ anthropic claude-fable-5-2 KF --options '{"max_tokens": 32000}' --review "$X/K" ) &
read_ google gemini-3.8-flash G &
read_ openai gpt-6.2-sol S &
wait
for r in K G S KF; do
  echo "$r: 答え $(ls "$X/$r"/*.json 2>/dev/null | wc -l | tr -d ' ') 件、失敗 $(grep -c FAILED "$X/$r.log") 件"; grep FAILED "$X/$r.log" | head -2 | cut -c1-300
done
echo "=== 終わり：$(( ($(date +%s) - START) / 60 )) 分。Claude に「終わりました」と伝えてください。 ==="
