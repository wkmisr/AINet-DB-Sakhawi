#!/bin/bash
# 抽出された関係を、別の会社のモデル（gpt-6.2-sol）に本文と突き合わせて確かめさせる。WK の Mac のターミナルで実行する。
#   cd ~/Desktop/aind-trial && git pull
#   bash tools/pipeline/run_relations.sh first100_B174
# 二つの機械が一致した関係は抜き取りだけ、割れたものと誤りやすい型だけを人が見る。
# 終わった伝記は飛ばすので、途中で止まっても同じ命令でやり直せる。
set -u
NAME=${1:?usage: run_relations.sh LIST_NAME}
cd "$(dirname "$0")/../.." || exit 1
O=${OUT_DIR:-$HOME/aind_silver/batch_$NAME}
P=tools/pipeline
C=$P/lists/${NAME}_relation_claims.json
W=${WORKERS:-4}
[ -f "$C" ] || { echo "関係の一覧がありません: $C"; exit 1; }
[ -d "$O/inputs" ] || { echo "伝記の本文がありません: $O/inputs"; exit 1; }
START=$(date +%s)
echo "=== 1. 検証（gpt-6.2-sol）==="
python3 $P/verify_relations.py run --claims "$C" --inputs "$O/inputs" --provider openai --model gpt-6.2-sol --out "$O/relations_check/V" --workers $W || { echo "失敗した分があるので、まとめには進みません。この画面を Claude に伝えてください。"; exit 1; }
echo "=== 2. まとめ ==="
python3 -I $P/verify_relations.py merge --claims "$C" --run "$O/relations_check/V" --out "$O/relations_check/rows.json" --overrides $P/lists/${NAME}_overrides.json
echo "=== 終わり：$(( ($(date +%s) - START) / 60 )) 分。結果は $O/relations_check ==="
echo "Claude に「終わりました」と伝えてください。"
