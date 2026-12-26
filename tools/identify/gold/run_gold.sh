#!/bin/bash
# 金の試行（8伝記・74言及）を一度に走らせる。WK の Mac のターミナルで、試行の作業ツリーから実行する。
#   cd ~/Desktop/aind-trial && git pull && bash tools/identify/gold/run_gold.sh ~/aind_silver/gold_20261216
# 入力は GOLD/inputs/*.json（Claude が作ったもの）。終わった伝記は飛ばすので、途中で止まっても同じ命令でやり直せる。
# 段：低位2つ（Haiku・Luna）→ 割れた言及だけ Sonnet と Flash → まとめ → 検証（gpt-6.2-sol）→ 一致の表。
# 銀の組と同じく、逆引きの一覧は渡さない（--without reverse）。
set -u
G=${1:?usage: run_gold.sh GOLD_DIR}
T=tools/identify/trial
W=4
run() { python3 $T/run_identify.py --provider "$1" --model "$2" --label "$3" --out "$G/runs/$3" --without reverse --workers $W "${@:4}"; }
cd "$(dirname "$0")/../../.." || exit 1
mkdir -p "$G/runs" "$G/verify"
echo "=== 1. 低位 ==="
run anthropic claude-haiku-5-5 H "$G"/inputs/*.json
run openai gpt-6-luna L "$G"/inputs/*.json
echo "=== 2. 割れた言及 ==="
python3 $T/cascade.py open --inputs "$G/inputs" --low H="$G/runs/H" --low L="$G/runs/L" --out "$G/inputs_open"
if ls "$G"/inputs_open/*.json >/dev/null 2>&1; then
  run anthropic claude-sonnet-5-5 S "$G"/inputs_open/*.json
  run google gemini-3.8-flash F "$G"/inputs_open/*.json
fi
echo "=== 3. まとめ ==="
python3 $T/cascade.py merge --inputs "$G/inputs" --low H="$G/runs/H" --low L="$G/runs/L" --upper "$G/runs/S" --label "H+L>S" --out "$G/runs/HL_S"
python3 $T/cascade.py merge --inputs "$G/inputs" --low H="$G/runs/H" --low L="$G/runs/L" --upper "$G/runs/F" --label "H+L>F" --out "$G/runs/HL_F"
echo "=== 4. 検証（gpt-6.2-sol）==="
for X in HL_S HL_F; do
  V="$G/verify/$X"
  python3 $T/verify_choice.py make --inputs "$G/inputs" --run "$X=$G/runs/$X" --out "$V"
  ls "$V"/choice/*.json >/dev/null 2>&1 && python3 $T/verify_choice.py run --provider openai --model gpt-6.2-sol --out "$V/runs/V" --workers $W "$V"/choice/*.json
  if ls "$V"/renew/*.json >/dev/null 2>&1; then
    python3 $T/run_identify.py --provider openai --model gpt-6.2-sol --label V_renew --out "$V/runs/V_renew" --without reverse --workers $W "$V"/renew/*.json
    python3 $T/verify_choice.py compare --dir "$V" --vrun "$V/runs/V" --renew "$V/runs/V_renew"
  else
    python3 $T/verify_choice.py compare --dir "$V" --vrun "$V/runs/V"
  fi
done
echo "=== 5. 受け渡し用にまとめる ==="
tar czf "$G/gold_results.tgz" -C "$G" runs verify inputs_open 2>/dev/null
echo "できたもの: $G/gold_results.tgz （Claude が端末連携で取り込む）"
