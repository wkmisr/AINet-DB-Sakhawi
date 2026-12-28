#!/bin/bash
# だれに本文を読ませるかを比べる。同じ伝記を、強いモデルに四通りの読み方で同時に読ませる（抽出だけ。同定はしない）。WK の Mac で実行する。
#   bash tools/pipeline/run_readers.sh compare20_processed
# 先に run_batch.sh（または run_all.sh）で $O/inputs と $O/extract/H（Haiku の答え）ができていること。
#   O  = Opus 5.6 が一人で読む            F  = Fable 5.2 が一人で読む
#   HF = Haiku の下書きを Fable が読み直す（旧方式に近い形）   OF = Opus の下書きを Fable が読み直す
# モデルに渡すのは本文（と下書き）だけで、既存データは渡さない。終わった伝記は飛ばすので、同じ命令でやり直せる。
set -u
NAME=${1:?usage: run_readers.sh LIST_NAME}
cd "$(dirname "$0")/../.." || exit 1
O=${OUT_DIR:-$HOME/aind_silver/batch_$NAME}; X=$O/extract; E=tools/extract/run_extract.py; W=${WORKERS:-6}
[ -d "$O/inputs" ] && [ -d "$X/H" ] || { echo "先に run_all.sh $NAME を走らせてください（$X/H がありません）。"; exit 1; }
OPT='{"max_tokens": 32000}'; START=$(date +%s)
read_() { python3 $E --provider anthropic --model "$1" --label "$2" --out "$X/$2" --workers "$W" --options "$OPT" "${@:3}" "$O"/inputs/*.json > "$X/$2.log" 2>&1; echo "$2 終わり"; }
mkdir -p "$X"
echo "三つを同時に走らせます。終わった順に表示します。"
( read_ claude-opus-5-6 O; read_ claude-fable-5-2 OF --review "$X/O" ) &
read_ claude-fable-5-2 F &
read_ claude-fable-5-2 HF --review "$X/H" &
wait
for r in O F HF OF; do
  echo "$r: 答え $(ls "$X/$r"/*.json 2>/dev/null | wc -l | tr -d ' ') 件、失敗 $(grep -c FAILED "$X/$r.log") 件"; grep FAILED "$X/$r.log" | head -2 | cut -c1-300
done
echo "=== 終わり：$(( ($(date +%s) - START) / 60 )) 分。Claude に「終わりました」と伝えてください。 ==="
