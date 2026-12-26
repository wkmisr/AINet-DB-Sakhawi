#!/bin/bash
# 金の様式のコピーを Mac 全体から探し（Spotlight と find）、どれが記入済みかを行数で示す。本文も記入内容も表示しない。
#   cd ~/Desktop/aind-trial && bash tools/extract/list_forms.sh
cd "$(dirname "$0")/../.." || exit 1
{ mdfind -name gold10 2>/dev/null; mdfind -name AIND_gold 2>/dev/null
  find "$HOME/aind_silver" "$HOME/Desktop" "$HOME/Downloads" "$HOME/Documents" "$HOME/Library/CloudStorage" -maxdepth 8 \( -name '*gold10*' -o -name '*AIND_gold*' \) 2>/dev/null
} | grep -i '\.xlsx$' | grep -v '/\.Trash/' | grep -v '/~\$' | sort -u | while IFS= read -r f; do
  python3 -I tools/extract/list_forms.py "$f"
done
