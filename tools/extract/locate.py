"""Finding quotes in the text of a biography (shared by the runner's check and the scorer).

The text and the quotes are compared after a light normalization (vowel signs and tatwīl dropped, alif forms,
ى→ي, ة→ه, runs of spaces), the same as tools/identify/gold/align_gold.py. Positions are in the normalized text.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'identify', 'gold'))
from align_gold import norm, norm_with_map   # noqa: E402


def starts_of(nt, nq):
    out, i = [], nt.find(nq)
    while i >= 0:
        out.append(i); i = nt.find(nq, i + 1)
    return out


def locate_items(text, items):
    """Model items, in the order given -> [(start, end) or None], flags.
    Each quote is taken at its first occurrence at or after the start of the item before it (so an item inside
    another is found inside it, and a repeated word is told apart by the order). If there is none from there on,
    the first occurrence anywhere is taken and the item is flagged 'out_of_order'."""
    nt, _ = norm_with_map(text)
    spans, flags, cur = [], [], 0
    for it in items:
        nq = norm(it.get('quote') if isinstance(it, dict) else '')
        st = starts_of(nt, nq) if nq else []
        if not st:
            spans.append(None); flags.append('not_in_text'); continue
        later = [s for s in st if s >= cur]
        s = later[0] if later else st[0]
        flags.append('' if later else 'out_of_order')
        spans.append((s, s + len(nq))); cur = s
    return spans, flags
