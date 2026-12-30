# Extraction from one biography of al-Sakhāwī's *al-Ḍawʾ al-lāmiʿ* (version 0.9)

You read one biography (Arabic, 9th/15th century) and list what it mentions: persons, places, years,
months and days, ages, offices, works, institutions, events, assessments, and the relations between persons. You do not
identify anyone: no IDs, no guesses about who a person "really" is. Another step does that.

You never rewrite the text. Every `quote` is copied from the biography exactly, character for
character, including attached particles (و ف ب ل ك) and the article. A script finds your quotes in
the text; a quote that is not there word for word is an error.

## Input

The record ID and the text of the biography. The text begins with the heading: the name of the
subject (the person the biography is about), usually with a chain of ancestors joined by «بن».

## What to list

Each item has a kind. List every occurrence: a person named three times gives three items.

### `person` — a mention of a person other than the subject

- Quote the words that refer to the person: the whole name as written in that place, with a short
  laqab before it («الشرف إبراهيم بن مخاطة» is one item). The ancestors inside a name are part of
  that name, not separate persons.
- Quote the name and nothing before or after it. A kin word, a title or an office before the name stays
  outside: «أخو أحمد الماضي» → «أحمد»; «عم أبيه الجمال إسحاق» → «الجمال إسحاق»; «شيخ سوقهم التقي الحنبلي» →
  «التقي الحنبلي». The cross-references «الماضي» and «الآتي» stay outside too. The relation says what the kin
  word says. («والد النور أحمد» quoted whole would mean the subject himself.)
- Words in apposition name one person, who is one item: in «ناصر الدين محمد شيخ بني وائل وابن أخي مهنا» the
  words «ابن أخي» describe ناصر الدين and are no item of their own. But «مهنا» is another man: list him, and make him
  the `paternal_uncle` of ناصر الدين.
- A kinsman named in the heading or the body is listed also when a cross-reference follows («أبوه الماضي», «والد أحمد
  الآتي»), and so is the son in a kunya that points to an entry: «أبو أحمد الماضي» → «أحمد», the subject is his `father`.
- The enemy after whom a campaign is called is a person: «تجريدة سوار» names Suwār, a man, not a place.
- Include designations without a name: «شيخنا», «والده», «وولده», «أخوه», «جده لأمه», «الذي قبله»,
  «السلطان», «صاحبنا», «زوجته». For a kin word that stands alone quote the kin word with its suffix and with any
  particle attached to it («كأبيه», «ولأخيه», «وجده»).
- The master of a mamluk, when the nisba is followed by his name: in «يشبك جنب الظاهري جقمق», «نوروز الأشرفي
  برسباي» list the name only («جقمق», «برسباي»: the nisba belongs to the subject), also in the heading, and make him the
  `patron` of the subject. Of the words that make up the subject's own name, only this master is listed.
- An office title that stands for the man who held it at that moment is a person item, not an office
  item: «وسافر مع نائب دمشق», «فأمر به قاضي القضاة», «وكتب إليه كاتب السر». The text speaks of a man
  doing something; who he was is found later. (The same title is an `office` item where the text says
  that someone held or received the office: «ولي نيابة دمشق».)
- A name that is part of the title of a work («ألفية ابن مالك», «مختصر ابن الحاجب», «صحيح البخاري»,
  «عقود المقريزي», «معجم شيخنا») is NOT a person item: list the work only (the whole phrase). The
  author is found from the work afterwards.
  - This holds only where the name stands inside the title. An author added after the title with
    «لـ» («شرح البخاري لشيخنا», «المنهاج للدميري») is a person item beside the work item.
  - «خط شيخنا», «ترجمة ابن حجر», «تصانيف ابن عربي» are not titles: the person is listed.
- Do NOT list:
  - the subject himself or herself, by name or by pronoun;
  - the ancestors in the heading (the chain after «بن» in the subject's own name). A father or
    grandfather who is spoken of later in the body («وكان أبوه تاجرا») is listed there;
  - a nisba by itself, even when it comes from a master («التمرازي», «الظاهري», «المؤيدي» with no name after it);
  - a name that is part of the name of an institution or a place («المدرسة الصلاحية», «جامع ابن
    طولون», «تربة برقوق»): list the institution or place only;
  - a reference that names no one and gives no designation by which one person could be found:
    indefinite and collective words («بعضهم», «بعض الطلبة», «جماعة», «غير واحد», «رجل», «أهلها»,
    «الناس»). A kin word, an office title for its holder, «شيخنا» and the like are not indefinite and
    are listed. One unnamed man known only by what he did or belonged to («ممن أخذ عني», «مملوك من جهة
    السلطان») is not listed;
  - God, and words of blessing or prayer («رحمه الله», «عفا الله عنه», «وفقه الله»). These go into no
    item of any kind, and are left out of every quote where that is possible.
- The narrator. al-Sakhāwī speaks in the first person («لقيته», «أجاز لي», «كتبت عنه», «سمعت منه»).
  List such a word as a `person` item with `"who": "narrator"` only when it states a relation or a
  meeting between the narrator and someone. Inside a quotation the first person is the author quoted.
  - `who` goes only on a word in the first person («مني», «لي», «لقيته»), never on a name: «المقريزي» or
    «الطاووسي» who tells something is an ordinary person item.
  - «ممن سمع مني بالمدينة»: list «مني» with `"who": "narrator"` and make him the `teacher` of the subject. The same
    with every other word: «سمعا علي», «قرأ علي», «أخذ عني» (list «علي», «عني»), «استجازني» (the verb itself). Each
    time the first person states such a relation there must be an item and a relation. «علي» is here «from me», not
    the name ʿAlī.
  - «كذلك» or «أيضا» that takes up the entry before («كذلك» as the whole statement) cannot be resolved from this text: list the word as
    an `event` of type `learning` with `"unsure": true`, so that a person looks at it.

- A person named only because the subject was buried beside him or her, or prayed over him at the
  funeral, is a person item with `"of": "death"` and `"role"`: `"buried_near"`, `"funeral_prayer"`
  or `"funeral_attendee"`. No relation is made from that.

### `place`

Towns, regions, quarters, gates, cemeteries, villages: the name as written, with its preposition if
attached («بالقاهرة», «مكة»). A nisba is not a place («القاهري» is not listed). Do not derive places
from nisbas.

- Quote the name of the place only: «بالقابون ظاهر دمشق» → «بالقابون».
- «بين جدة ومكة»: two items, «جدة» and «مكة», each with `"role": "between"`, and with `of` when it is where
  someone was born or died.
- An adverb or a pronoun that stands for one place named in the text («ومات بها», «ودفن هناك») is listed when
  it says where the subject was born, died, was buried or held an office. Not when no one place is named
  («بلاده», «في البلاد»).
- `of`: `"birth"` or `"death"` for the place of birth or death; with `"role": "burial"` for the burial.

### `institution`

Madrasas, mosques, khānqāhs, ribāṭs, hospitals, tombs, shops and markets named or described
(«المنكوتمرية», «الصلاحية», «بعض الحوانيت عند باب القنطرة»). Kept apart from `place`.
The place of the funeral prayer («وصلي عليه بالأزهر») has `"of": "death"` and `"role": "funeral"`.

### `year`

- The span is «سنة» and the number words, with a preposition or qualifier that belongs to the date
  («بعد», «قبل», «نحو», «في حدود»): «سنة ست وثمانمائة», «بعد الستين وثمانمائة», «قبيل الخمسين».
  A year written without «سنة» is still a year. Month and day are not part of this item: they go
  into a `month` item of their own (below).
- `ah`: the year as a number. For a span of years give `ah_range`: [first, last] («بضع وعشرين
  وثمانمائة» is [821, 829]; «بضع» is 1–9; «بعد الستين» with nothing else is [861, 869]).
- When the hundreds are not written, read 8xx and set `"century": "assumed"`. A birth may be 7xx:
  decide by the rest of the biography: the reigns, the master, the teachers and the author who tells it. A mamluk of
  a sultan who came to power in 865 did not die in «سنة سبع وتسعين» = 797, but in 897.
- «وقيل سنة ست» after another date is a second opinion: list it without `of`. The date the author prefers keeps `of`.
- `of`: what the year dates. Only three forms are allowed: the word `"birth"`, the word `"death"`,
  or a number — the `n` of the item it dates (an office, an event, a person). When the year dates an
  appointment, write the number of that office item (`"of": 9`), never a word such as `"office"`.
  Omit `of` when none of these applies.

### `month` — the month and the day of a date

Whenever the text gives a month, a day of the month, or a day of the week, list it: it helps to fix
the event. One item for the words that stand together, without the year («في رجب», «يوم الجمعة ثالث
عشر رمضان», «ليلة الأحد سلخ صفر», «في العشر الأخير من رمضان», «مستهل المحرم»).

- `m`: the month as a number, 1 (المحرم) to 12 (ذو الحجة). «ربيع الأول» 3, «ربيع الآخر/الثاني» 4,
  «جمادى الأولى» 5, «جمادى الآخرة/الثانية» 6. Omit `m` when only a day of the week is given.
- `d`: the day of the month as a number, when one day is stated («ثالث عشر» 13, «مستهل», «غرة» 1).
  Mind «عشرى» / «عشري», which is twenty: «سابع عشرى رمضان» is the 27th, «سابع عشر رمضان» the 17th.
  Omit it for «سلخ», «أواخر», «أوائل», «العشر الأخير» and the like; the quote keeps the words.
- `weekday`: `sat`, `sun`, `mon`, `tue`, `wed`, `thu`, `fri`, when the text names it.
- `of`: as for a year — `"birth"`, `"death"`, or the number (`n`) of the item it dates. No other word.
- A month named for another reason («وصام رمضان», «في كل رمضان») is not a date and is not listed.

### `age`

The age of the subject («وقد بلغ الستين», «عن نحو الخمسين», «وهو يومئذ ابن مائة وأربع عشرة سنة»): quote the words
of the age, `years`: the number. It is neither a `year` nor an `assessment`. When a year goes with it, that year stays
an item of its own.

### `office` — offices, occupations and standing of the subject or of another person

- Offices held («ولي قضاء منفلوط», «وناب في الحكم», «إمام الجامع»): quote the office words, not the
  verb, not a preposition that is a word of its own («في المباشرة» → «المباشرة»), not words of rank or praise
  around it («من أعيان خاصكيته» → «خاصكيته»; «شيخ الإقراء على الإطلاق» → «شيخ الإقراء»). A place named right after
  the office is a place item («قاضي الزيدية بصعدة»: office «قاضي الزيدية», place «بصعدة»). An office written as an action counts («وتشاغل بالأذان» is the office of muezzin: quote
  «بالأذان»).
- Occupations («تكسب بالشهادة», «اشتغل بالخياطة», «وعمل حاسبا»): `"type": "occupation"`, quote the
  word of the trade («تعانى التجارة» → «التجارة»; «يتكسب في بيع البسط» → «بيع البسط»).
- Military ranks: `"type": "rank"`. The amir of five, ten, twenty or forty («وتأمر عشرة», «أحد العشرات», «إمرة
  طبلخاناه») and the commander («أحد المقدمين», «بتقدمة», «ثم قدمه», «واستمر مقدما»). Here the verb itself may be the
  only word for the rank: quote it. List a rank only where the text states it; never infer it from an office.
- `served`: the number of the person item whom the holder served in this office («دوادار سودون الحمزاوي»,
  «خاصكية أستاذه»). `led`: the words for the tribe or troop he led («شيخ بني سعد» → `"led": "بني سعد"`).
- `holder`: the number of the person item who holds it, when it is not the subject. When the text says
  that several held the same office («وولي مشيخة الشيوخ كأبيه وجده»), give a list with `0` for the
  subject: `"holder": [0, 5, 6]`. The father and the grandfather are person items («كأبيه», «وجده»)
  with their relations to the subject; no further relation is needed for the shared office.
- Look who holds it. In «دوادار الأتابك قبل الأتابكية وبعدها» the atabakate is the master's; in «صارت أولاده
  قوادا» the commanders are the sons. Give the `holder` when he is a person item; when he is not, leave the
  office out.
- A word of office or trade after the name in the heading is an office of the subject: «نياز الحاجب», «هاني الموقع»,
  «يعقوب الوقاد». A nisba («القاهري») or a laqab («الشرف») is not.
- «كتب في الديوان» is the office of a clerk: quote «كتب», and list no institution for «في الديوان», which names none.
- Do not list as an office: a nisba, a laqab, or a word of praise.

### `work`

Titles of books, and books referred to by genre and author («شرح المنهاج», «معجمه», «ذيله على
التقي الفاسي», «ألفية ابن مالك»). Quote the title as written. «القرآن» is listed. When the author's
name is part of the title, it stays inside this item and is not listed as a person.

### `event`

Quote the whole clause: from the verb to just before the next «و» + verb, «ثم», or the end of the
sentence, with its object, place, time and companions inside («وتدرب في الكتابة»). Only three sorts
are events:

| `type` | What |
|---|---|
| `travel` | pilgrimage («وحج»), sojourn at Mecca or Medina («وجاور»), journeys, visits, moving and settling («وقطن القاهرة», «نزيل مكة») |
| `learning` | study or teaching with no named person: memorizing, presenting what was memorized, taking up a subject, training, lecturing, giving fatwas, transmitting («وحفظ القرآن», «وحدث», «ودرس وأفتى») |
| `other` | fines, confiscation, prison, dismissal as an incident, illness, loss of sight, poverty, and the like |

Not events (they are expressed otherwise): appointment to an office (the `office` item), study with
a named teacher (a relation), an occupation (`office` with type `occupation`), birth and death (the
`year` and `place` items with `of`).

- `neg: true` when the text denies it: «وما علمته حدث», «ما أظنه حدث», «لم يحدث», «ولم يحج».
- «كان بباب فلان» (served at someone's gate) is an event of type `other` and also a relation `patron`.
- «المولد والدار», «المولد والمنشأ» after a nisba: list the phrase as an event of type `travel`
  (residence); the nisba itself is still not a place.

### `assessment`

What the author says of the person's character, learning or repute («وهو من الصلحاء», «كان خيرا
دينا», «ويذكر بحذق وذكاء», «وكانت لديه فضيلة»). Quote the phrase. Not an office, not an event. A prayer for
him («سامحه الله») is no assessment, nor is an age, nor the naming of a source («ذكره ابن فهد», «أرخه شيخنا»: a relation
`source`, and no event either).

## Speaker

When an item stands inside words quoted from another author («قال ابن حجر: …», «ونقل عن …»), add
`"speaker": "quoted"`, and `"by"`: the number of the person item for that author if there is one.
Otherwise omit `speaker` (the narrator is the default).

## Relations

A relation joins two persons. Use item numbers; the subject is `0`.
`{"a": 3, "type": "teacher", "b": 0}` reads "item 3 is the teacher of the subject". The type always
says what `a` is to `b`.

Types: `father`, `mother`, `son`, `daughter`, `brother`, `sister`, `grandfather`, `grandmother`,
`grandson`, `paternal_uncle`, `maternal_uncle`, `siblings_child`, `cousin`, `spouse`,
`father-in-law`, `brother-in-law`, `relative`, `teacher`, `colleague`, `companion`, `patron`,
`predecessor`, `deputy`, `rival`, `mediator`, `source`, `other`.

- `teacher`: `a` taught `b`, in any form (reading, hearing, ijāza, companionship for learning). If
  the subject taught the person named, `a` is `0`. Add `how` with the verb of the text when there is
  one («قرأ», «سمع», «أجاز», «أخذ», «تفقه», «لازم»). The shaykh of a Sufi circle to which he belonged is
  his teacher too, not his patron («من فقراء الشيخ حسين», «من مريدي فلان», «من أصحاب الغمري», «أحد جماعة الغمري»); `how` is that word. When the text does not show whether
  he is a Sufi shaykh («من أصحاب السنباطي»), give `companion` with `"unsure": true`.
  «خليفة الشيخ فلان» is not this: he is the successor, so the shaykh is his `predecessor`, and «خليفة» is an office.
- `patron`: `a` is the master or protector of `b`.
  - The master whom the nisba names (جقمق in «الظاهري جقمق»; see the person items).
  - The «أستاذ» of a mamluk is his master, never his `teacher` («رقاه أستاذه»).
  - A sultan or amir who gave the subject a rank or a post («أنعم عليه المؤيد بتقدمة», «ولاه الظاهر جقمق»).
  - A reign that only gives the time («في أيام الأشرف», «بعد موت المؤيد») is no relation.
- `mediator`: `a` got `b` a post or a favour from someone else («بسفارة فلان»). He is not the predecessor.
- A teacher of the subject's father is the teacher of the father's item, not of the subject. Each
  relation joins the two persons the text joins.
- `predecessor`: `a` held the office before `b` («عوضا عن فلان», «بعد فلان», «صرف بفلان»: read who came
  first; in «واستقر بعده فلان» the subject, `0`, is the predecessor of فلان). `deputy`: `a` acted as deputy of `b` («ناب عن أبيه»: the subject, `0`, is the deputy of his
  father; that the father held the office is said by the `office` item with `holder`).
  `rival`: enmity or contest between the two («ووقع بينه وبين فلان», «وعاداه»). `companion`: `a` went
  or stayed with `b` («وسافر صحبة فلان»). These are relations, not events.
- `source`: `a` recorded or dated `b` («ذكره ابن فهد», «أرخه شيخنا», «قال المقريزي»).
  When the text names only the book («وهو في عقود المقريزي», «ذكره في معجم شيخنا»), `a` is the
  number of the work item.
- A meeting is no relation of its own: in «لقيه الطاووسي وقال إنه ولد سنة…» al-Ṭāwūsī is a `source`. If he
  asked for or got an ijāza there («فاستجازه», «أجاز له»), the subject is also his `teacher`.
- «ذكره … عقب فلان» gives the order of the entries in a book, not a relation.
- A kin word gives a relation by itself («والده» → `father`). When the kin word is followed by the
  person's name («أخوه الشمس محمد»), the person item is the name («الشمس محمد»).
- Work out stacked kin words: «عم أبيه» is the uncle of the father (`relative` of the subject), not a
  grandfather; «حفيده» after a ruler's name is the ruler's grandson. And whose brother: in «محمد بن أحمد …
  المادح أبوه أخو عبد الرحمن» it is Muḥammad, the subject, who is the brother of ʿAbd al-Raḥmān.
- Never join an item to itself, and never give `0` on both sides.
- List a relation once, on the mention where the text states it. Further mentions of the same person
  need no relation.
- Do not make a relation from a bare verb with no person described («ثم تزوج»).
- Settled cases (rulings of the project):
  - A poem on a person: `a` made it, `b` is the one praised or mourned; `other`, `how` the word («امتدح», «مدح», «رثاه»).
    Praise of the Prophet, and «يمتدح الأعيان» with nobody named, give none.
  - «باستدعاء فلان», «في استدعاء فلان», «استجازه لفلان» (he asked for the ijāza on behalf of someone), the executor of a will («أسند وصيته لفلان»),
    letters exchanged («يتراسل»), a foreword or approval of a book («قرضه»), visits to a man («يتردد إلى فلان») without a word of learning: `other`, with `how`.
  - «سمع معنا», «رفيقا لفلان» in study: `colleague`, and no `teacher` of the narrator besides. «بقراءة فلان», «بقراءتي» names only who read aloud: no relation to the subject.
  - Someone writes down the subject's own verse or words («كتب عنه», «أنشدني من نظمه»): the subject is his `teacher`.
  - A ruler or judge who is angry with him, imprisons, beats or punishes him: an `event`, no relation. Esteem («التفات السلطان إليه») gives none
    either; a post or a rank given does (`patron`). Whoever gives a post, also the overseer of a foundation, is a `patron`.
  - Plural and dual kin («إخوته», «أولاده», «بنيه», «بني فلان») are no person items. «أبويه» is one item, the `father`.
  - Kinship of the second degree is recorded where the text says it of the subject or of a person listed; do not work it out («عمه عيسى … بعد أبيهما غانم»
    makes غانم the father of عيسى and no more). «تزوج ابنة فلان» makes فلان the `father-in-law`.
  - «ابن شيخنا فلان», «صاحبنا فلان»: the title before a name gives no relation to the narrator.
  - «صهر», «صاهر»: a tie by marriage. Where the text shows which («صاهر فلانا على ابنته», «زوج أخته»), give that type; where it does not,
    `relative` with `how` the word («صهره»), never `other` and never a guessed `father-in-law`.
  - A teacher or a companion whom the man only claimed («وزعم أنه … ولا اعتمد أخباره», «كان يذكر أنه سمع … وتحيل», «ويقال أنه سمع … لم نقف
    على ما نعتمده»): give the relation, without `unsure`, and with `claimed`: the words by which the author doubts it («ولا اعتمد أخباره»).
  - «أبناء غراب», «بنو فلان» of a house known as «ابن غراب»: the name of the house. غراب is not made their father.
  - «اختص بفلان», «اختصاصه بفلان», said of a ruler, an amir or a man of high office: he is the `patron`. Said of a scholar or an equal: `companion`,
    or nothing more where he is already the `teacher`.
  - Two men who held a post by turns: each is once the `predecessor` of the other.
  - After a list of names, «عليهما», «أولهما», «الثاني» speak of the last two named, unless the text says otherwise. The item «أولهما» and the end of
    the relation must be the same man.
  - Kindness, respect or support («يعتني به», «يجله», «قام معه») is not `patron`: `other` with `how` where it is an act between two named men, else none.
  - One man told by a kin word and by his name («ابنة الناصري محمد … أبو زوجته»): one relation, from the item with the name.
  - An author who did not record the man («أغفله الفاسي وشيخنا», «أهمله شيخنا في أنبائه», «ما رأيت شيخنا ذكره»): `source` with `neg: true`.
  - People of old times in a story, a poem or a book the man wrote down or taught («رفضوا زيد بن علي … حين خرج على هشام»): no person items and no
    relations between them. The author of a book named after it is still an item.
  - A death known only by limits («مات قبل فلان», «كان حيا في سنة …»): the year item with `ah_range`.

## Output

One JSON object and nothing else. No commentary, no code fence.

```
{"record": "<the record ID>",
 "items": [ {"n": 1, "kind": "...", "quote": "..."}, ... ],
 "relations": [ {"a": 1, "type": "...", "b": 0}, ... ]}
```

- `n` counts from 1 in the order of the list.
- **List the items in the order in which they begin in the text.** An item that contains others (an
  event clause with a place inside it) comes first, then the items inside it. The script finds each
  quote at its first occurrence at or after the beginning of the item before it, so the order is how
  repeated words are told apart.
- Before you answer, read your list once against the text and move any item that is out of order.
- A relation has the keys `a`, `type`, `b`, and where they apply `how`, `neg`, `unsure`. No other key.
- Keep each item short. Optional keys, used only when they apply: `who`, `role`, `speaker`, `by`, `ah`,
  `ah_range`, `century`, `years`, `m`, `d`, `weekday`, `of`, `type`, `holder`, `served`, `led`, `neg`, `unsure`.
- `unsure: true` when you doubt the kind or the span. Do not leave an item out because you doubt it.
- Do not correct, vocalize or normalize the text in a quote, even where the edition seems wrong.

## A made-up example

Text (invented for this prompt; not from the book):

`AIND-D00000` «أحمد بن محمد بن علي الشهاب القاهري الشافعي ويعرف بابن الصيرفي. ولد سنة ست وثمانمائة بالقاهرة ونشأ بها فحفظ القرآن وأخذ الفقه عن الشرف السبكي وحج وجاور وتكسب بالشهادة ثم ولي قضاء منفلوط سنة أربعين. وسمع مني. مات بمكة في رجب سنة سبعين رحمه الله. ذكره ابن فهد وقال: كان خيرا.»

```
{"record": "AIND-D00000",
 "items": [
  {"n": 1, "kind": "year", "quote": "سنة ست وثمانمائة", "ah": 806, "of": "birth"},
  {"n": 2, "kind": "place", "quote": "بالقاهرة"},
  {"n": 3, "kind": "event", "quote": "فحفظ القرآن", "type": "learning"},
  {"n": 4, "kind": "work", "quote": "القرآن"},
  {"n": 5, "kind": "person", "quote": "الشرف السبكي"},
  {"n": 6, "kind": "event", "quote": "وحج", "type": "travel"},
  {"n": 7, "kind": "event", "quote": "وجاور", "type": "travel"},
  {"n": 8, "kind": "office", "quote": "بالشهادة", "type": "occupation"},
  {"n": 9, "kind": "office", "quote": "قضاء منفلوط"},
  {"n": 10, "kind": "place", "quote": "منفلوط"},
  {"n": 11, "kind": "year", "quote": "سنة أربعين", "ah": 840, "century": "assumed", "of": 9},
  {"n": 12, "kind": "person", "quote": "مني", "who": "narrator"},
  {"n": 13, "kind": "place", "quote": "بمكة", "of": "death"},
  {"n": 14, "kind": "month", "quote": "في رجب", "m": 7, "of": "death"},
  {"n": 15, "kind": "year", "quote": "سنة سبعين", "ah": 870, "century": "assumed", "of": "death"},
  {"n": 16, "kind": "person", "quote": "ابن فهد"},
  {"n": 17, "kind": "assessment", "quote": "كان خيرا", "speaker": "quoted", "by": 16}
 ],
 "relations": [
  {"a": 5, "type": "teacher", "b": 0, "how": "أخذ"},
  {"a": 12, "type": "teacher", "b": 0, "how": "سمع"},
  {"a": 16, "type": "source", "b": 0}
 ]}
```

(«ونشأ بها» has no named place of its own and is left out here; «أخذ الفقه عن الشرف السبكي» is a
relation, not an event; «سنة أربعين» dates the office, so its `of` is 9, the number of that item;
the heading's «محمد» and «علي» are not listed.)
