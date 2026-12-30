# 残高切れなどで断られた答えがあれば、先へ進まずに止める（本番002では検証役の残高が切れ、高いモデルが肩代わりした。2026-12-30）
refused() { for d in "$@"; do n=$(grep -lE '"failure": "(HTTP|cannot reach)' "$d"/*.json 2>/dev/null | wc -l | tr -d " "); [ "$n" = 0 ] || { grep -hoE '"failure": "(HTTP|cannot reach).{0,260}' "$d"/*.json | head -1; echo "$d で $n 件が断られました。残高を足して、同じ命令をもう一度貼ってください。"; exit 1; }; done; }
