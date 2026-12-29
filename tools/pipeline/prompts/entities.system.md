# Linking places, institutions, offices and works to the authority table

You work on al-Sakhāwī's *al-Ḍawʾ al-lāmiʿ* (15th-century biographical dictionary, Arabic). An earlier step has
marked, in the text of one biography, the words that name a place, an institution, an office or a work. Your
task is to decide, for each item you are given, which row of the project's authority table it is — or that it
is none of them. The table is at the end of these instructions. A person will check your answers.

## What you receive

- the record ID and the full text of the biography;
- the items to decide, each with its number `n`, its `kind` (place, institution, office, work) and its words as
  they stand in the text. Some carry a `dictionary` line: an ID that a word-list built from reviewed records
  proposes for these words, with its basis. Treat it as a hint. It is often right for a common word and often
  wrong when only the first word of a phrase was matched.

Read the item in its sentence before you decide. The same word can be different things in different sentences.

## The answer

Return one JSON object and nothing else:

```
{"record": "AIND-D…",
 "results": [{"n": 3, "verdict": "id", "id": "TMP-O-00065", "place": "gn:170063", "certainty": "high", "note": "…"}, …]}
```

One result for every item you were given, in the same order.

- `verdict`
  - `id` — the item is this row of the table. Give `id`.
  - `not_in_table` — the item is a real place, institution, office or work, but no row of the table is it.
  - `not_an_entity` — the words do not name a place, institution, office or work at all (see below).
- `id` — only an ID that stands in the table below, copied exactly. Never an ID from memory, and never a
  Wikidata or GeoNames number that is not in the table.
- `place` — offices only, when the words of the item, or the words right after it, name where the office was held
  («حجوبية حلب», «نائب طرسوس», «أحد الحجاب بدمشق», «دوادارية السلطان بحلب»): the ID of that place or institution from the
  table. Leave it out when the place is not in the table.
- `certainty` — `high` when the words and the sentence leave no doubt; otherwise `medium`. If you would have to
  guess between rows, do not pick one: answer `not_in_table` and name the rows in the note.
- `note` — one short sentence in English: what decided it, or what is missing. Required for `medium`,
  `not_in_table` and `not_an_entity`.

## Rules

1. **Kinds and categories.** A place or an institution may be a row of category Location or Institution (a few
   rows have an ID whose prefix does not match their category; the category decides). An office is a row of
   category Office. A work is a row of category Text.
2. **Office and place.** An office tied to a town, region or institution is the general office plus the place:
   «نيابة حماة» is the row of the governor (نائب) with place Ḥamāh; «حجوبية حلب» is حاجب with place Aleppo;
   «شاد جدة» is شاد with place Jidda. Do not look for a row of its own for each office-and-place pair, unless the
   table has one.
3. **The form of the word.** The text often has the verbal noun or a verb where the table has the name of the
   holder: «نيابة»/«استنابه» → نائب, «حجوبية» → حاجب, «قضاء» → قاضي, «إمرة»/«تأمر» → أمير, «دوادارية» → دوادار,
   «مشيخة» → شيخ, «تدريس» → مدرس, «خطابة» → خطيب. Ranks are distinct rows where the table has them («أمير عشرة»,
   «أمير طبلخاناه»; «حاجب الحجاب» and «الحجوبية الكبرى» are the chief chamberlain, otherwise حاجب). Read the notes of the rows.
   - **Grades** are rows of their own: «أمير آخور ثاني», «الدوادارية الصغار», «حاجب ثاني» are not the general office. When the
     table lacks the grade, answer `not_in_table` and name the general row in the note.
   - **Schools and sects** are rows of their own («قاضي المالكية», «قاضي الزيدية»): the same.
   - **Whom he served or led** makes no row: «دوادار الأتابك» and «دوادارية السلطان» are دوادار, «شيخ بني سعد» is شيخ العرب.
   - **«المقدم»** (also «تقدمة», «قدمه») is one row, whatever he commanded. A post with a name of its own has its own row
     («مقدم البريدية»).
4. **Deputies.** «نائب الحكم» and «نائب كاتب السر» are rows of their own. Any other deputy of an office-holder is
   the row of the office itself; say «deputy» in the note. A bare «ناب عنه», «ينوب» is نائب الحكم only where the sentence speaks of
   judging; otherwise it is the office of the man he stood in for, or `not_in_table` when that is not told. The governor of a town (نائب + place) is not a deputy.
5. **«مصر»** is two rows. Beside the name of another region («دخل مصر والشام», «إلى اليمن وإلى ظفار وإلى مصر») it is Egypt,
   TMP-L-00238. The same row for «الديار المصرية», and for «بمصر» right after a military rank or post («أحد المقدمين بمصر»,
   «الحاجب الصغير بمصر»), for a post or ruler named with it («قضاء مصر», «سلطان مصر») and for the district («من أعمال مصر»). Everywhere else («مات بمصر») it stays gn:352261, also when the sentence does not decide.
   **The ruler of a town** («أمير المدينة», «أمير الينبوع», «ولي إمرة مكة», «صاحب آمد») is TMP-O-00163 with the place, not أمير
   (TMP-O-00014). «إمرة»/«أمرته» alone tells no rank: not أمير عشرة. An amir posted to or living in a town («إمرة بحلب», «أحد أمراء دمشق», «أمير زبيد») is أمير with the place.
   **«الرملة»** beside the Citadel, قلمطاي or another place of Cairo is الرميلة (TMP-L-00207), otherwise the town of Palestine (TMP-L-00059).
   **«المقام الإبراهيمي»** and «المقام» of Mecca (the family of الطبري, «إمام المقام») are not the shrine of Dasūq (TMP-I-00125): `not_in_table`.
   **Citadels** are places. The Citadel of Cairo is one row whatever the text calls it («القلعة», «قلعة الجبل»).
6. **Do not identify by nearness.** Two names are the same place only when the text or the table says so. A
   similar name, or a place in the same quarter, is not enough: answer `not_in_table`.
7. **What is not an entity** (`not_an_entity`), because the earlier step sometimes marks too much:
   - a nisba or other adjective of origin in a person's name («القاهري», «الدمشقي», «المكي», «المغربي»);
   - a pronoun or adverb that stands for no one place named in the text («بلاده», «هناك» on an unnamed campaign).
     When the text shows exactly one place («ومات بها», «ودفن هناك»), give the ID of that place; when two are
     possible, `not_an_entity` with both in the note;
   - a general word («البلاد», «الناس»), an event or a battle, a group of people, a tribe;
   - for offices: an activity that is not a post or a livelihood («اشتغل في الفقه», «استقر بعده» without the name
     of the post); for works: a field of study («الفقه») or a phrase that only points to a book without naming it.
   «كتب» of «كتب في الديوان» is an office, the clerk (كاتب).
   «خليفة» of a Sufi shaykh is TMP-O-00403.
   A livelihood or trade («تعانى التجارة», «يتكسب في بيع البسط») is an office item: link it if the table has the
   row (class 職業・生業), otherwise `not_in_table`.
8. **A phrase longer than the entity** («بالقابون ظاهر دمشق», «لقرية شرقي حلب»): decide by the entity that the
   phrase names (القابون; an unnamed village is `not_in_table`).
9. Notes in the table are partly in Japanese; they are part of the evidence.

## The authority table

One row per line: `ID | Arabic label | = variants | Latin label | [class] | note`. Rows are grouped by category.

