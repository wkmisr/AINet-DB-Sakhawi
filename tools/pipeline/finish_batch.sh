#!/bin/bash
# 本番の束の仕上げ（モデルは呼ばない）：三つ目の判定を当て、組み立て、検査する。 finish_batch.sh BATCH_DIR NAME OUT_DIR REPO_ROOT
set -eu
B=$1; N=$2; O=$3; ROOT=$4; D="$(cd "$(dirname "$0")" && pwd)"; L="$D/lists/${N}"; F=(); V=()
[ -f "${L}_fixes.json" ] && F=(--fixes "${L}_fixes.json"); [ -f "${L}_overrides.json" ] && V=(--overrides "${L}_overrides.json")
[ -f "${L}_review.json" ] && V+=(--review "${L}_review.json")
python3 "$D/judge.py" summary --dir "$B"
python3 "$D/judge.py" settle --dir "$B" "${F[@]}"
python3 "$D/apply_judge.py" "$B" "${F[@]}" > "$B/judge/applied.txt"; grep -A99 "^{" "$B/judge/applied.txt"; grep "NOT FOUND" "$B/judge/applied.txt" || true
rm -rf "$O"; python3 "$D/assemble.py" "$B" "$O" --label J --run HL_S_J "${V[@]}" --registry "$ROOT/authority/entities_registry.tsv" --corpus "$ROOT/0__DawForAIND_renumbered_B54_split20260905.txt"
python3 "$D/check_records.py" "$O" --main "$ROOT" --batch "$B" | tail -4
python3 "$D/check_logic.py" "$O"
python3 "$D/registry_candidates.py" "$O" "$ROOT"
