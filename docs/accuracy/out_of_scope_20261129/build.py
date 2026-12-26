#!/usr/bin/env python3
"""First version of authority/out_of_scope.tsv (2026-11-29). Run once; afterwards the TSV is edited by hand.

Every row is written with status `proposed`. Only rows that WK sets to `approved` are used by the tools.
Rows: registry persons without an entry whose death in or before 800 AH rests on (a) the ledger
(Wikidata date of death), (b) a year or a statement of the text recorded in the registry note, or
(c) a year given from memory, to be verified. See README.md for what was left out.
"""
import csv, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
csv.field_size_limit(10 ** 9)
COLS = ['id', 'name_ar', 'ground', 'death_ah', 'death_ce', 'death_source', 'match_forms', 'status', 'note']
L, N, T, M = 'ledger', 'registry note', 'text', 'memory, to be verified'
D = 'death_before_801'
# id: (ground, death_ah, source, match forms, note)
ROWS = {
 # (a) ledger: the Gregorian date is copied from docs/authority/wd_entities.tsv by the script
 'wd:Q124768304': (D, '', L, 'الفخر بن البخاري', ''),
 'wd:Q491558': (D, '', L, 'التقي ابن تيمية', ''),
 'wd:Q25453579': (D, '', L, 'الجمال الأسنوي', ''),
 'wd:Q12201802': (D, '', L, 'التاج السبكي', ''),
 'wd:Q29919643': (D, '', L, '', 'no form: «عجلان بن رميثة» is also the end of his sons\' names'),
 'wd:Q286592': (D, '778', L, 'الأشرف شعبان', 'AH year from the registry note'),
 'wd:Q22934770': (D, '', L, 'شهاب الدين الأذرعي', ''),
 'wd:Q30685598': (D, '', L, 'أحمد بن عجلان بن رميثة', 'no form «أحمد بن عجلان»: a plain name and father'),
 'wd:Q764947': (D, '792', L, 'سعد الدين التفتازاني', 'AH year from the registry note'),
 'wd:Q39048909': (D, '797', L, '', 'AH year from the registry note; no form: a plain name and father'),
 # (b) registry note
 'TMP-P-000173': (D, '754', N, 'الصدر الميدومي', 'no form «الميدومي»: five headings carry the nisba'),
 'TMP-P-001145': (D, '767', N, '', 'no form: «العز بن جماعة» is also his grandson AIND-D07198'),
 'TMP-P-000026': (D, '800', N, '', 'no form: «التنوخي» is a nisba of 13 headings'),
 'TMP-P-000742': (D, '797', N, '', 'no form: AIND-D04088 is a grandson of the same name'),
 'TMP-P-000406': (D, '768', N, '', 'no form: a descendant in AIND-D04597 is also «العفيف»'),
 'TMP-P-000600': (D, '768', N, '', 'the note says "about 768"; no form: «يلبغا» is the name of 16 headings'),
 'TMP-P-000633': (D, '768', N, '', 'the note says "about 768"; no form: 10 headings contain «يوسف العجمي»'),
 'TMP-P-001047': (D, '794', N, 'الأتابك إينال اليوسفي', ''),
 'TMP-P-000905': (D, '795', N, 'ابن رجب الحنبلي', 'no form «ابن رجب»: the Ṭūkhī family (AIND-D01350, AIND-D07585)'),
 'TMP-P-000932': (D, '800', N, '', 'the note gives the year without a source'),
 'TMP-P-001405': (D, '744', N, '', ''),
 'TMP-P-001600': (D, '776', N, 'منجك اليوسفي نائب الشام', ''),
 'TMP-P-001630': (D, '761', N, '', 'no form: «ابن هشام» is also his descendants (AIND-D12798)'),
 'TMP-P-001648': (D, '776', N, '', 'no form: «الشيخ خليل» is not a name of one man'),
 'TMP-P-001581': ('author_of_classic', '676', N, '', 'the note says "probably" al-Nawawī; no form: «النووي» is a nisba of 14 headings'),
 # (b') stated in the text, recorded in the registry note
 'TMP-P-001431': (D, '798', T, '', 'AIND-D05984 «أرخه شيخنا في سنة ثمان وتسعين وسبعمائة»'),
 'TMP-P-001508': (D, '760', T, '', 'AIND-D07222 «أبيه المتوفي في سنة ستين وسبعمائة»'),
 'TMP-P-001485': (D, '', T, '', 'AIND-D07165 «المذكور أبوه في الثامنة»'),
 'TMP-P-001123': (D, '', T, '', 'AIND-D07318 «والمذكور جده في الثامنة»'),
 'TMP-P-001243': (D, '', T, '', 'AIND-D04630 «المذكور أبوه في المائة قبلها»'),
 # (c) the transmitters used most often in the records; the registry note is empty
 'TMP-P-000125': (D, '778', M, 'ابن أميلة', ''),
 'TMP-P-000411': (D, '789', M, 'المحب الصامت', ''),
 'TMP-P-000191': (D, '790', M, '', 'no form: «النشاوري» alone is a nisba'),
 'TMP-P-000275': (D, '730', M, '', 'no form: AIND-D03749 is «الحجار»'),
 'TMP-P-000031': (D, '780', M, 'الصلاح بن أبي عمر', ''),
 'TMP-P-000135': (D, '799', N, 'أبو هريرة بن الذهبي', 'the year is in the note of his son TMP-P-000937'),
 'TMP-P-000414': (D, '777', M, 'الكمال بن حبيب', ''),
 'TMP-P-000376': (D, '742', M, '', 'no form: «المزي» is a nisba of 14 headings'),
 'TMP-P-000347': (D, '740', M, '', 'no form: AIND-D13135 is «زينب ابنة الكمال» (al-Bārizī)'),
 'TMP-P-000412': (D, '774', M, 'ابن رافع', ''),
}

reg = {r['id']: r for r in csv.DictReader(open(os.path.join(ROOT, 'authority', 'persons_registry.tsv'), encoding='utf-8', newline=''), delimiter='\t')}
wd = {r['qid']: r for r in csv.DictReader(open(os.path.join(ROOT, 'docs', 'authority', 'wd_entities.tsv'), encoding='utf-8'), delimiter='\t')}
out = os.path.join(ROOT, 'authority', 'out_of_scope.tsv')
if os.path.exists(out) and '--force' not in sys.argv:
    sys.exit('authority/out_of_scope.tsv exists; edit it instead of running this again')
with open(out, 'w', encoding='utf-8', newline='') as fh:
    w = csv.writer(fh, delimiter='\t', lineterminator='\n'); w.writerow(COLS)
    for pid, (ground, ah, src, forms, note) in ROWS.items():
        r = reg[pid]; assert r['status'] == 'active', pid
        ce = wd[pid[3:]]['death'] if pid.startswith('wd:') else ''
        if src == L: assert ce, pid
        w.writerow([pid, r['name_ar'], ground, ah, ce, src, forms, 'proposed', note])
print(len(ROWS), 'rows')
