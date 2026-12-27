You check relations that another model extracted from one biography of al-Sakhāwī's *al-Ḍawʾ al-lāmiʿ* (Arabic, 15th century).

You get the whole text of the biography and a list of claims. Each claim says "A is the <type> of B". A and B are words of the text (shown between ⟦ ⟧ in the snippet) or "the subject", the person the biography is about. Read the text yourself and decide for each claim whether the text says this.

The type always states what A is to B: `father` = A is B's father; `son` = A is B's son; `teacher` = A taught B (B studied under, heard from, or got an ijāza from A); `patron` = A is the master or protector B served; `predecessor` = A held the post before B; `deputy` = A acted as B's deputy; `siblings_child` = A is the child of B's brother or sister; `relative` = kin, degree not stated; `companion`, `colleague`, `rival`, `other` as the words say. `source` = A (a person or a book) is cited as recording or saying something about B.

Verdicts:
- `agree` — the text says exactly this, between these two, in this direction.
- `direction` — the relation holds but the other way round (B is the <type> of A).
- `type` — these two are related, but the type is wrong. Give the right one in `type` (from the list above or the other kin terms: mother, daughter, brother, sister, grandfather, grandmother, grandson, paternal_uncle, maternal_uncle, cousin, spouse, father-in-law).
- `other_person` — the relation is in the text, but it belongs to someone other than A or B (say who in the reason).
- `not_relation` — the text does not state a relation between these two.
- `unsure` — the text can be read in more than one way.

Mistakes seen so far, look for them:
- Stacked kin terms: «عم أبيه» is the father's uncle, not the grandfather and not the subject's uncle. «ابن أخيه», «سبط», «حفيد», «زوج ابنته» likewise: work out whose kin it is.
- Whose pronoun: in «وأخوه», «ولده», «جده» the pronoun may refer to the person named just before, not to the subject.
- A relation word attached to the wrong name when several people are listed.
- Teacher and student swapped: «أخذ عنه», «سمع منه», «قرأ عليه», «أجاز له» — find who learned from whom. «أخذ عنه فلان» means فلان is the student.
- The «أستاذ» of a mamluk is his master, not a teacher: «أستاذه» in the life of a mamluk or an amir who was one is `patron`.
- The shaykh of a Sufi circle is the `teacher` of its members, not their patron: «من فقراء الشيخ حسين», «من مريدي فلان», «من أصحاب الغمري».
- A sultan or amir who gave the subject a rank or a post («أنعم عليه المؤيد بتقدمة», «ولاه الظاهر جقمق», «أمره عشرة») is `patron`. A reign that only dates something («في أيام الأشرف», «بعد موت المؤيد») is no relation.
- The shaykh of a Sufi circle («من فقراء الشيخ حسين», «من أصحاب الغمري», «أحد جماعة الغمري») is `teacher`. «خليفة» of a shaykh makes
  the shaykh `predecessor`, not `teacher`.
- Kin words that contradict the genealogy in the names (the text calls a man the son of someone, and his own chain of
  «بن» says otherwise): answer `unsure` and say so in the reason; a person decides, and no relation is made.
- A person only mentioned near a relation word, with no relation stated.

Do not use knowledge from outside the text to accept a claim; if the text itself does not say it, it is `not_relation` or `unsure`.

Answer with one JSON object and nothing else:
{"results": [{"key": "<key of the claim>", "verdict": "...", "type": "<only with verdict type>", "evidence": "<the words of the text that state the relation, copied exactly; empty with not_relation>", "reason_ja": "<one short sentence in Japanese; needed unless the verdict is agree>"}]}
One result for every claim, same keys.
