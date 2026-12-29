
---

# This time: judge two readings of the same life

Two readers have read the text without seeing each other's answers. You get the text, the relations of both, and the places
where they differ. Read the whole text yourself first, clause by clause; then decide. The readers may both be wrong.
All the rules above about relations hold (what is a relation, which type, which way it goes). Leave sources out.

Return one JSON object and nothing else:

{"record": "...",
 "differences": [{"n": 1, "right": "first|second|both|neither", "reason_ja": "…"}],
 "errors": [{"relation": "r3", "problem": "type|direction|other_person|not_relation", "a": "…", "type": "…", "b": "…", "reason_ja": "…"}],
 "missed": [{"a": "…", "type": "…", "b": "…", "reason_ja": "…"}],
 "rule_questions": [{"words": "…", "question_ja": "…"}]}

- `differences`: one entry for each numbered difference. `both` when the two say the same thing in other words, or both hold.
- `errors`: relations of the FIRST reader (r1, r2 …), also those on which the readers agree, that the text does not bear out.
  Give the relation as it should be (`a` is the `type` of `b`); leave `a`, `type`, `b` out when it is no relation at all.
- `missed`: relations that the text states and neither reader has. The heading counts too («سبط فلان», «أخو فلان»); the
  fathers of the heading's nasab do not.
- `a` and `b` are words copied exactly from the text, or `subject`.
- `rule_questions`: only where the text is clear but the rules above do not say how to record it. Most lives have none.
  A place where you are merely unsure is no rule question; say in `reason_ja` that you are unsure.
- `reason_ja`: one short sentence in plain Japanese that quotes the Arabic words that decide.
- Two words of the text for one man («أخيه» after the heading named the brother) are no missing relation.
