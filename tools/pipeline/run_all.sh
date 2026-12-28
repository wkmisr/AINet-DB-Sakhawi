#!/bin/bash
# 伝記の一覧を、抽出・同定（run_batch.sh）から番号付け（run_entities.sh）まで一つの命令で走らせる。WK の Mac のターミナルで実行する。
#   cd ~/Desktop/aind-trial && git fetch && git checkout extract-trial-20261218 && git pull
#   bash tools/pipeline/run_all.sh next25_by_length
# 終わった伝記は飛ばすので、途中で止まっても同じ命令でやり直せる。関係の検証（run_relations.sh）は、Claude が一覧を作ったあとに走らせる。
set -u
NAME=${1:?usage: run_all.sh LIST_NAME}
D="$(cd "$(dirname "$0")" && pwd)"
bash "$D/run_batch.sh" "$NAME" || { echo "抽出・同定で止まりました。この画面を Claude に見せてください。"; exit 1; }
bash "$D/run_entities.sh" "$NAME" || { echo "番号付けで止まりました。この画面を Claude に見せてください。"; exit 1; }
echo "=== 全部終わりました。Claude に「終わりました」と伝えてください。==="
