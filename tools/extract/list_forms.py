#!/usr/bin/env python3
"""Which copies of the gold form are filled in? Prints, for each xlsx given, the number of annotation rows per sheet.
No text of the biographies and no annotation is printed.

  python3 -I tools/extract/list_forms.py FILE.xlsx [FILE.xlsx ...]
"""
import os, sys, time, io, contextlib
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'identify', 'gold'))
from align_gold import read   # noqa: E402

for p in sys.argv[1:]:
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            d = read(p, 'x')
        rows = [len(d[t]['rows']) for t in sorted(d)]
        note = f"sheets {len(rows)}, rows per sheet {rows}, total {sum(rows)}"
    except Exception as e:
        note = f'cannot read ({type(e).__name__})'
    st = os.stat(p)
    print(f"{time.strftime('%Y-%m-%d %H:%M', time.localtime(st.st_mtime))}  {st.st_size:>8} bytes  {note}\n    {p}")
