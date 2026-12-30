#!/bin/bash
# 本番の束を、拾い出しから三つ目の判定まで一つの命令で走らせる（新方式への切り替え：WK 2026-12-29）。WK の Mac で実行する。
#   bash tools/pipeline/run_production.sh prod_001
# 段：読む（Opus 5.6、独立に Gemini 4 Carbon）→ 同定（Haiku 5.5・GPT-6 Luna → Sonnet 5.5 → 検証 GPT-6.2 Sol）→ 番号付け
#     → 食い違いと決まらなかった分を Fable 5.2 が裁く。
# 終わった伝記は飛ばすので、途中で止まっても同じ命令でやり直せる。
set -u
NAME=${1:?usage: run_production.sh LIST_NAME}
D="$(cd "$(dirname "$0")" && pwd)"; cd "$D/../.." || exit 1
command -v caffeinate >/dev/null && caffeinate -i -w $$ &          # 走っている間は Mac を眠らせない
# 低い段の二つが同じ人を答えた言及は、1割の抜き取りと «ابن فلان» だけ検証する。検証役が決めなかった言及は、すべて三つ目の判定に回す（WK 2026-12-29）
export READER=O WORKERS=${WORKERS:-12} SPARE=1
export BATCH=${BATCH-1}      # 読む段と関係の判定は Batch API（WK 2026-12-29）。急ぐときだけ BATCH= を前に付けて通常の API に戻す
O=$HOME/aind_silver/batch_${NAME}_O; J=$O/judge; START=$(date +%s)
bash "$D/run_all.sh" "$NAME" | grep -v "終わりました"
OK=${PIPESTATUS[0]}; . "$D/refused.sh"
[ "$OK" = 0 ] && [ -d "$O/entities_final" ] || { echo "途中で止まりました。この画面を Claude に見せてください。"; exit 1; }
mkdir -p "$J"
echo "=== 三つ目の判定（claude-fable-5-2）：関係 ==="
python3 tools/pipeline/judge.py relations --inputs "$O/inputs" --a "$O/extract/O" --b "$O/extract/K" --model claude-fable-5-2 --out "$J/relations" --workers $WORKERS ${BATCH:+--batch}
N=$(ls "$O"/extract/O/AIND-*.json | wc -l | tr -d " "); G=$(ls "$J"/relations/AIND-*.json 2>/dev/null | wc -l | tr -d " ")
[ "$N" = "$G" ] || { echo "関係の判定が $N 件のうち $G 件です。残高を確かめて、同じ命令をもう一度貼ってください。"; exit 1; }
echo "=== 三つ目の判定（claude-fable-5-2）：人物 ==="
python3 tools/pipeline/judge.py open --identify "$O/identify" --out "$J/persons_open"
ls "$J"/persons_open/*.json >/dev/null 2>&1 && python3 tools/identify/trial/run_identify.py --provider anthropic --model claude-fable-5-2 --label J --out "$J/persons" --workers $WORKERS "$J"/persons_open/*.json
mkdir -p "$J/persons"; refused "$J/persons"
python3 tools/pipeline/judge.py summary --dir "$O"
echo "=== 全部終わり：$(( ($(date +%s) - START) / 60 )) 分。Claude に「終わりました」と伝えてください。 ==="
