#!/bin/bash
# 伝記の一覧を、抽出 → 同定（低位2つ → 割れた言及だけ上の段 → 検証）まで通しで走らせる。WK の Mac のターミナルで実行する。
#   cd ~/Desktop/aind-trial && git fetch && git checkout extract-trial-20261218 && git pull
#   bash tools/pipeline/run_batch.sh first100_B174          # はじめの100件
#   bash tools/pipeline/run_batch.sh compare10_processed    # 処理済みの10件（既存データとの食い違いを見る）
# API キーは環境変数（~/.zshrc）。終わった伝記は飛ばすので、途中で止まっても同じ命令でやり直せる。
# 出るもの：$O（本文の語句を含むので Mac の外に出さない。Claude は端末連携で読む）。
# モデル（WK 2026-12-26 了承）：抽出 claude-haiku-5-5（考える分なし、指示文 0.5）。
#   同定 claude-haiku-5-5・gpt-6-luna → 割れた言及 claude-sonnet-5-5 → 検証 gpt-6.2-sol（WK 裁定 2026-12-17）。
# 試行との違い：逆引きの一覧を渡す（試行では採点のために外していた）。
set -u
NAME=${1:?usage: run_batch.sh LIST_NAME   (tools/pipeline/lists/LIST_NAME.txt)}
cd "$(dirname "$0")/../.." || exit 1
LIST=tools/pipeline/lists/$NAME.txt
# 処理済みの伝記で新旧を比べるとき（$NAME.blind がある一覧）は、その伝記の既存データをモデルに見せない
[ -f "${LIST%.txt}.blind" ] && export AIND_HIDE="$PWD/$LIST" && echo "既存データを伏せて走らせます。"
[ -f "$LIST" ] || { echo "一覧がありません: $LIST"; exit 1; }
# BATCH=1：読む段（H・O・K とも）を Batch API で走らせる（半額。WK 2026-12-29）。同定・検証・番号付けは通常の API のまま。
# READER：だれが本文を読むか。H = Haiku（これまで）、O = Opus 5.6（2026-12-29 の比較で採用の候補。二人目の読み手 Gemini 4 Carbon を同時に走らせる）
READER=${READER:-H}; SUF=""; [ "$READER" = H ] || SUF=_$READER
O=${OUT_DIR:-$HOME/aind_silver/batch_$NAME$SUF}
P=tools/pipeline; E=tools/extract; T=tools/identify/trial
W=${WORKERS:-4}
I=$O/identify
mkdir -p "$O/extract" "$I/runs" "$I/verify"
START=$(date +%s)
echo "=== 1. 入力（コーパスから本文）==="
python3 -I $P/make_inputs.py "$LIST" "$O" || exit 1
echo "=== 2. 抽出 ==="
read_() { python3 $E/run_extract.py --provider "$1" --model "$2" --label "$3" --out "$O/extract/$3" --workers $W ${BATCH:+--batch} "${@:4}" "$O"/inputs/*.json; }
case $READER in
  H) read_ anthropic claude-haiku-5-5 H --options '{"thinking": {"type": "disabled"}}' ;;
  O) # 前の比較（run_readers*.sh）の答えがあれば使う
     for r in O K; do [ -d "$HOME/aind_silver/batch_$NAME/extract/$r" ] && [ ! -d "$O/extract/$r" ] && cp -R "$HOME/aind_silver/batch_$NAME/extract/$r" "$O/extract/$r"; done
     read_ google gemini-4-carbon K > "$O/second_reader.log" 2>&1 &
     read_ anthropic claude-opus-5-6 O --options '{"max_tokens": 32000}' ;;
  *) echo "READER は H か O です。"; exit 1 ;;
esac
# 読めていない伝記が残ったまま先へ進まない（本番002の1回目は1件の壊れた答えで60件が抜けた。2026-12-29）
N=$(ls "$O"/inputs/AIND-*.json | wc -l | tr -d " "); G=$(ls "$O/extract/$READER"/AIND-*.json 2>/dev/null | wc -l | tr -d " ")
[ "$N" = "$G" ] || { echo "抽出が $N 件のうち $G 件しかできていません。ここで止めます。"; exit 1; }
echo "=== 3. 抽出の結果 → 同定の入力 ==="
python3 -I $P/extract_to_mentions.py --inputs "$O/inputs" --run "$O/extract/$READER" --out "$I" || exit 1
if ! ls "$I"/inputs/*.json >/dev/null 2>&1; then echo "同定に回す言及がありません。"; exit 0; fi
run() { python3 $T/run_identify.py --provider "$1" --model "$2" --label "$3" --out "$I/runs/$3" --workers $W "${@:4}"; }
# 残高切れなどで断られた答えがあれば、先へ進まずに止める（本番002では検証役の残高が切れ、高いモデルが肩代わりした。2026-12-30）
refused() { for d in "$@"; do n=$(grep -lE '"failure": "(HTTP|cannot reach)' "$d"/*.json 2>/dev/null | wc -l | tr -d " "); [ "$n" = 0 ] || { grep -hoE '"failure": "(HTTP|cannot reach).{0,260}' "$d"/*.json | head -1; echo "$d で $n 件が断られました。残高を足して、同じ命令をもう一度貼ってください。"; exit 1; }; done; }
echo "=== 4. 同定：低位2つ ==="
run anthropic claude-haiku-5-5 H "$I"/inputs/*.json
run openai gpt-6-luna L "$I"/inputs/*.json
refused "$I/runs/H" "$I/runs/L"
echo "=== 5. 割れた言及だけ上の段 ==="
python3 $T/cascade.py open --inputs "$I/inputs" --low H="$I/runs/H" --low L="$I/runs/L" --out "$I/inputs_open"
ls "$I"/inputs_open/*.json >/dev/null 2>&1 && run anthropic claude-sonnet-5-5 S "$I"/inputs_open/*.json
mkdir -p "$I/runs/S"; refused "$I/runs/S"
python3 $T/cascade.py merge --inputs "$I/inputs" --low H="$I/runs/H" --low L="$I/runs/L" --upper "$I/runs/S" --label "H+L>S" --out "$I/runs/HL_S"
echo "=== 6. 検証（gpt-6.2-sol）==="
V="$I/verify/HL_S"
python3 $T/verify_choice.py make --inputs "$I/inputs" --run "HL_S=$I/runs/HL_S" --out "$V" ${SPARE:+--low H="$I/runs/H" --low L="$I/runs/L"}
ls "$V"/choice/*.json >/dev/null 2>&1 && python3 $T/verify_choice.py run --provider openai --model gpt-6.2-sol --out "$V/runs/V" --workers $W "$V"/choice/*.json
refused "$V/runs/V"
if ls "$V"/renew/*.json >/dev/null 2>&1; then
  python3 $T/run_identify.py --provider openai --model gpt-6.2-sol --label V_renew --out "$V/runs/V_renew" --workers $W "$V"/renew/*.json
  refused "$V/runs/V_renew"
  python3 $T/verify_choice.py compare --dir "$V" --vrun "$V/runs/V" --renew "$V/runs/V_renew"
else
  python3 $T/verify_choice.py compare --dir "$V" --vrun "$V/runs/V"
fi
wait
[ "$READER" = O ] && echo "二人目の読み手：$(ls "$O/extract/K"/AIND-*.json 2>/dev/null | wc -l | tr -d " ") 件、失敗 $(grep -c FAILED "$O/second_reader.log") 件"
echo "=== 終わり：$(( ($(date +%s) - START) / 60 )) 分。結果は $O ==="
echo "Claude に「終わりました」と伝えてください（Claude が端末連携で $O を読みます）。"
