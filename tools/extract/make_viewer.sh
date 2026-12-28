#!/bin/bash
# 判定用のビューアーを作って開く。採点をやり直し（API は呼ばない）、一覧の各行に本文の前後と日本語訳（機械訳）を付ける。
#   cd ~/Desktop/aind-trial && git pull && bash tools/extract/make_viewer.sh
# 別のモデル・種類を見るとき：RUN=L KIND=person bash tools/extract/make_viewer.sh
set -u
X=${EXTRACT_DIR:-$HOME/aind_silver/extract_20261218}
RUN=${RUN:-H}; KIND=${KIND:-person}
cd "$(dirname "$0")/../.." || exit 1
bash tools/extract/run_extract.sh > "$X/scores/rescore.log" 2>&1 || { tail -20 "$X/scores/rescore.log"; exit 1; }
OUT="$X/scores/viewer_${RUN}_${KIND}.html"
python3 tools/extract/make_review_viewer.py --review "$X/scores/review_local.tsv" --inputs "$X/inputs" --out "$OUT" --run "$RUN" --kind "$KIND" || exit 1
open "$OUT"
