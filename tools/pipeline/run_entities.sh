#!/bin/bash
# 抽出した地名・施設・官職・著作に典拠表の番号を付ける。run_batch.sh のあとに、WK の Mac のターミナルで実行する。
#   cd ~/Desktop/aind-trial && git pull
#   bash tools/pipeline/run_entities.sh first100_B174
#   bash tools/pipeline/run_entities.sh compare10_processed
# 段：辞書（典拠表と校閲済みレコードの語形）で決まるものを先に決める → 残りと要確認の分だけモデルに判断させる。
# モデルは二つ走らせて比べる（試行）：claude-sonnet-5-5（採用する答え）と claude-haiku-5-5（比較用）。
# 典拠表の全行を指示文に入れるので、1回目の呼び出しだけ少し時間がかかる（2回目からはキャッシュ）。
# 終わった伝記は飛ばすので、途中で止まっても同じ命令でやり直せる。
set -u
NAME=${1:?usage: run_entities.sh LIST_NAME}
cd "$(dirname "$0")/../.." || exit 1
READER=${READER:-H}; SUF=""; [ "$READER" = H ] || SUF=_$READER
O=${OUT_DIR:-$HOME/aind_silver/batch_$NAME$SUF}
P=tools/pipeline
if [ -f "$P/lists/$NAME.blind" ]; then export AIND_HIDE="$PWD/$P/lists/$NAME.txt" AIND_LEXICON="$PWD/$P/lists/${NAME}_lexicon.tsv"; fi
W=${WORKERS:-4}
[ -d "$O/extract/$READER" ] || { echo "抽出の結果がありません: $O/extract/$READER  先に run_batch.sh を走らせてください。"; exit 1; }
START=$(date +%s)
. $P/refused.sh
echo "=== 1. 辞書で番号付け ==="
python3 -I $P/link_entities.py --inputs "$O/inputs" --run "$O/extract/$READER" --out "$O/entities" || exit 1
echo "=== 2. モデルに回す分 ==="
python3 -I $P/resolve_entities.py make --inputs "$O/inputs" --entities "$O/entities" --out "$O/entities_open" || exit 1
if ls "$O"/entities_open/*.json >/dev/null 2>&1; then
  echo "=== 3. モデル（claude-sonnet-5-5）==="
  python3 $P/resolve_entities.py run --provider anthropic --model claude-sonnet-5-5 --label S --out "$O/entities_runs/S" --workers $W "$O"/entities_open/*.json
  echo "=== 4. モデル（claude-haiku-5-5、比較用）==="
  python3 $P/resolve_entities.py run --provider anthropic --model claude-haiku-5-5 --label H --out "$O/entities_runs/H" --workers $W "$O"/entities_open/*.json
fi
mkdir -p "$O/entities_runs/S" "$O/entities_runs/H"
refused "$O/entities_runs/S" "$O/entities_runs/H"
echo "=== 5. まとめ ==="
python3 -I $P/resolve_entities.py merge --entities "$O/entities" --run S="$O/entities_runs/S" --run H="$O/entities_runs/H" --out "$O/entities_final"
echo "=== 終わり：$(( ($(date +%s) - START) / 60 )) 分。結果は $O/entities_final ==="
echo "Claude に「終わりました」と伝えてください。"
