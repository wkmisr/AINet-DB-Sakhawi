#!/bin/bash
# 読み手を Opus 5.6（二人目は Gemini 4 Carbon）にした新方式を、処理済みの伝記で確かめる。二つの束を同時に走らせる。WK の Mac で実行する。
#   bash tools/pipeline/run_confirm.sh
#   compare20_processed：拾い出しは済んでいるので、同定と番号付けだけ。
#   confirm24_processed：まだ使っていない24件（400字未満10、400〜1,499字10、1,500字以上4）。初めから通しで。
# 既存データはモデルに見せない。終わった伝記は飛ばすので、同じ命令でやり直せる。
set -u
D="$(cd "$(dirname "$0")" && pwd)"; mkdir -p "$HOME/aind_silver"
export READER=O WORKERS=${WORKERS:-6}
START=$(date +%s)
echo "二つの束を同時に走らせます。画面にはしばらく何も出ません。"
for n in compare20_processed confirm24_processed; do
  ( bash "$D/run_all.sh" $n > "$HOME/aind_silver/log_${n}_O.txt" 2>&1; echo "$n: 終了コード $?" ) &
done
wait
for n in compare20_processed confirm24_processed; do
  f="$HOME/aind_silver/log_${n}_O.txt"; echo "--- $n：失敗 $(grep -c FAILED "$f") 件"; grep FAILED "$f" | head -2 | cut -c1-300; tail -2 "$f"
done
echo "=== 終わり：$(( ($(date +%s) - START) / 60 )) 分。Claude に「終わりました」と伝えてください。 ==="
