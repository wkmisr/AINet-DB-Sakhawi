#!/usr/bin/env python3
"""Records in aind-yaml 0.1 and mARkdown from the results of one batch (trial).

    assemble.py BATCH_DIR OUT_DIR [--verdicts persons.json] [--entity-verdicts entities.json]
                [--overrides overrides.json] [--translations ja.json] [--label H] [--run HL_S]

Reads, for every biography of the batch:
  inputs/<id>.json                 the text and the mark of the corpus ($ man, $$ woman, $$$ reference)
  extract/<label>/<id>.json        the items and relations of the extraction
  identify/runs/<run>/<id>.json    the answer of the identification for each person mention
  identify/set_aside.tsv           mentions that were not sent to the identification (the narrator)
  entities_final/<id>.json         the registry numbers of offices, places, works and institutions
and writes OUT_DIR/meta/<id>.yml, OUT_DIR/text/<id>.md and OUT_DIR/report.tsv.

What a person decided comes in from outside and always wins over the machine:
  --verdicts          {"<id>.m<n>": {"decision": accept|other|undetermined|not_found|out_of_scope|not_person, "id": ...}}
  --entity-verdicts   {"<id>.n<n>": {"decision": accept|other|not_in_table|not_an_entity|unsure, "ref": ..., "place": ...}}
  --manual-extract    a directory of <id>.json written by hand, used where the extraction gave no usable answer
  --reference-targets a table id, target, cert, basis: where each reference ($$$) points to
  --overrides         {"<id>.m<n>": {"quote": "...", "cert": "high", "drop": true, "flip": true, "note": "..."}}
                      quote: mark these words instead (they must stand inside the words the extraction quoted);
                      flip: turn the relations of this mention round; relations: put these in place of the
                      relations of this mention; drop: leave the mention out; leave_out: the same, but after the verdicts
                      on the relations are applied (use this once a page has shown them by number); same_as: "m<n>" of the same
                      biography, when two mentions without a number are one person; cert: of a number a
                      person chose; ref: a number given by hand where the identification was not run.

A mention keeps the number the extraction gave it (item 7 is m7), so that the keys of the identification and of
the verdicts stay valid. The body of the .md file is the text of the input with tags only added: taking the tags
out gives the text back, and the script stops if it does not.

Not produced here (the extraction does not give them): the elements of the name in the heading, name_only,
English translations. The tag letter B for a work and the key `holder` of a state are additions to
docs/schema/aind-yaml-0.1.md and have to be agreed before the format is fixed.
"""
import argparse, csv, glob, json, os, re, sys, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from extract_to_mentions import raw_spans, FIRST_PERSON, NARRATOR   # noqa: E402

NO_FATHERS = False          # --no-fathers: leave out the fathers that the rule sets from the heading
KIN = {'father', 'mother', 'son', 'daughter', 'brother', 'sister', 'grandfather', 'grandmother', 'grandson',
       'paternal_uncle', 'maternal_uncle', 'siblings_child', 'cousin', 'spouse', 'father-in-law', 'son-in-law', 'brother-in-law', 'relative',
       'maternal_grandfather', 'maternal_grandmother', 'uncle', 'aunt', 'maternal_aunt', 'paternal_aunt', 'ancestor'}
LETTER = {'person': 'P', 'place': 'T', 'institution': 'I', 'year': 'Y', 'month': 'L', 'office': 'O', 'work': 'B',
          'event': 'E', 'assessment': 'V', 'age': 'A'}
TAG = re.compile(r'@[A-Z]\d+\[m\d+\] ')
PROCLITIC = 'وفبلك'
# words that are a kin term with a suffix: the letters before them are particles («وجده», «كأبيه», «ولأخيه»)
KIN_WORD = re.compile(r'^(أب[يو]ه|أبا?ه|والد[هت]?[هم]?ا?|أم[هه]ا?|جد[هت]?[هم]?ا?|أخ[يو]ه|أخت[هه]ا?|ولد[هي]?[هم]?ا?|ابن[هت]?[هم]?ا?|'
                      r'عم[هه]ا?|خال[هه]ا?|زوج[هت]?[هم]?ا?|صهر[هه]ا?|حفيد[هه]ا?|سبط[هه]ا?|شيخ[هن]ا?|أستاذ[هه]ا?|قريب[هه]ا?)$')
_LIGHT = [("أ", "ا"), ("ٱ", "ا"), ("آ", "ا"), ("إ", "ا"), ("ى", "ي"), ("يء", "ء"), ("ىء", "ء"), ("ؤ", "ء"),
          ("ئ", "ء"), ("ک", "ك"), ("ی", "ي"), ("ۀ", "ه")]
FIVE = {'أبي': 'أبو', 'أبا': 'أبو', 'أخي': 'أخو', 'أخا': 'أخو', 'ذي': 'ذو', 'ذا': 'ذو', 'بني': 'بنو'}


def light(t):
    """OpenITI's light normalization, as tools/viewer/to_v01.py (trial/yaml-markdown) applies it."""
    t = unicodedata.normalize('NFKC', t)
    for a, b in _LIGHT:
        t = t.replace(a, b)
    return t


def norm_ar(q, p=0):
    q = ('ا' + q[p:] if q[p - 1] == 'ل' and q[p:p + 1] == 'ل' else q[p:]) if p else q      # «للقاهرة» is ل + القاهرة
    w = q.split()
    if len(w) > 1 and w[0] in FIVE:
        w[0] = FIVE[w[0]]
    return light(' '.join(w))


def proclitics(quote, kind, known):
    """How many letters at the head of the quote are particles and not part of the word.
    Counted only where it can be told: before the article, before a kin word, before a word the registry has."""
    if kind in ('event', 'assessment', 'year', 'month'):
        return 0
    w = quote.split()[0]
    for p in (2, 1):
        if len(w) > p + 1 and all(c in PROCLITIC for c in w[:p]) and (p == 1 or w[0] in 'وف'):      # two particles begin with «و» or «ف»: «بباب» is ب + باب
            rest = w[p:]
            if rest.startswith('ال') or (w[p - 1] == 'ل' and rest.startswith('ل')):
                return p
            if KIN_WORD.match(rest) or light(rest) in known:
                return p
    return 0


# a tag begins at the name itself (WK 2026-12-28): not at a preposition written as a word of its own, and for persons
# not at a word of kinship («خاله شرف الدين», «ابن أخيه الناصري محمد»), which the relation tells
PREP = re.compile(r'[وف]?(?:في|فى|من|إلى|إلي|على|عن|عند) (?=\S)')
KIN_HEAD = re.compile(r'[وفبلك]{0,2}(?:(?:ابن|ابنة|بنت|زوج) )?(?:أب[يو]|أبا|والد|والدت|أم|جد|جدت|أخ[يو]|أخا|أخت|ولد|ابن|ابنت|عم|عمت|خال|خالت|'
                      r'زوج|زوجت|صهر|حفيد|سبط|قريب)(?:ه|ها|هما|هم) (?:لأبيه |لأمه |لأبيها |لأمها )?(?=\S)')
NOT_A_NAME = re.compile(r'(?:الماضي|الماضية|الآتي|الآتية|المذكور|المذكورة|الملقب|المدعو|المعروف|و\S*(?:ه|ها))(?: |$)')


def trim(quote, kind):
    """How many letters at the head of the marked words are left out of the tag."""
    if kind in ('event', 'assessment'):
        return 0
    m = (KIN_HEAD if kind == 'person' else PREP).match(quote)
    return m.end() if m and not NOT_A_NAME.match(quote[m.end():]) else 0


def century(quote, d):
    """`century: assumed` says that the hundreds are not in the words («سنة ست وتسعين»); told by the words, not by the model."""
    if 'ah' not in d and 'notBefore' not in d:
        return
    if re.search(r'مائ|مئ|ماي', quote):
        d.pop('century', None)
    elif re.search(r'سنة|عام|أعوام', quote):
        d['century'] = 'assumed'


# the words with which the life begins when no full stop stands before it («… الشافعي ممن حفظ القرآن», «… المقدسي ولد سنة ثمانين»)
LIFE = (r'ولد (?!ال|شيخ|أخ|أخي |أخو |صاحب|ابن|بن )|مولده |مات |ماتت |و?ممن |أجاز له |[وف]?(?:سمع|سمعت|لقيته|رأيته|اشتغل|كان|قدم|أخذ|أخذت|حفظ|نشأ|استقر|سكن|ولي|'
        r'خدم|حج|باشر|ناب|قرأ|تفقه|صحب|تنزل|اختص|جاور|توجه|سلك|تكسب|تردد|رحل|انتمى|أسلم|ارتد|لازم|عرض|أحضر|أقام|يكثر|يذكر|تعانى) |ومات |وقد |وهو (?!ابن|أخو|والد|أصغر|أكبر|بكنيته)|'
        r'ذكره |أرخه |قاله |سقت |استجزته |رام |قال |[وف]?رأيت |وتكرر |وذكره |له ذكر ')


def heading_of(text):
    """The heading ends at the first full stop, before the birth or death when only a comma stands there, or where the life begins."""
    h = text.split(' . ')[0].rstrip(' .').strip() if ' . ' in text else text.rstrip(' .')
    h = re.split(r' ?، ?(?=(?:ولد|ولدت|مات|ماتت) )', h)[0].strip()
    m = next((m for m in re.finditer(r'(?<= )(?:' + LIFE + ')', h)          # not in the middle of a clause: «لكونه كان», «بحيث باشر», «حتى مات»
              if not re.search(r'(?:^| )(?:\S*لكونه|\S*كونه|فيما|بحيث|حتى|أن|أنه|كما|الذي|ممن|من|ما|قد|كأبيه|لم) $', h[:m.start()])), None)
    return h[:m.start()].rstrip(' ،.') if m and len(h[:m.start()].split()) > 2 else h


def join_dates(o):
    """The date as the converted records write it: ah 867, '867-11' or '867-11-09'; the weekday stays beside it."""
    if isinstance(o, dict):
        for k, v in o.items():
            for d in (v if k == 'dates' else [v] if k == 'date' else []):
                if isinstance(d, dict) and isinstance(d.get('ah'), int) and isinstance(d.get('m'), int):
                    d['ah'] = f"{d['ah']}-{d.pop('m'):02d}"
                    if isinstance(d.get('d'), int):
                        d['ah'] += f"-{d.pop('d'):02d}"
            join_dates(v)
    elif isinstance(o, list):
        for x in o:
            join_dates(x)


def father_chain(name):
    """«هاشم بن قاسم بن خليفة القرشي» -> «قاسم بن خليفة»: the genealogy after the first name. None when the heading has none,
    or when «بن» comes only after a title («يحيى الشرف بن برية» is a by-name, not a father)."""
    w = name.split()

    def unit(i):                                    # the words of one name: «عبد الله», «أبي بكر», «الشهاب أحمد»
        if i >= len(w):
            return i
        if w[i] in ('عبد', 'أبي', 'أبو', 'ابو', 'ابي') or (i + 1 < len(w) and w[i + 1] == 'الله'):
            return i + 2
        if i + 1 < len(w) and w[i + 1] in ('بك', 'بيك', 'باك'):
            return i + 2
        if i + 2 < len(w) and w[i + 1] == 'الدين' and not w[i + 2].startswith('ال') and w[i + 2] not in ('بن', 'ابن') and i + 3 < len(w) and w[i + 3] in ('بن', 'ابن', 'بك'):
            return unit(i + 2)                      # «علاء الدين علي بك»
        if w[i].startswith('ال') and i + 1 < len(w) and not w[i + 1].startswith('ال') and w[i + 1] not in ('بن', 'ابن') and w[i + 2:i + 3] != ['الدين']:
            return i + 2                            # «الشهاب أحمد», but «المكرم | برهان الدين»
        return i + 1
    i = unit(0)
    if i >= len(w) or w[i] != 'بن':
        return None
    start = i + 1
    while i < len(w) and w[i] in ('بن', 'ابن'):
        end = i = unit(i + 1)
    return ' '.join(w[start:end]) or None


CATEGORY = {}            # {registry id: category}, filled in main
METHODS = {'سمع': 'TMP-S-00003', 'أجاز': 'TMP-S-00004', 'استجاز': 'TMP-S-00004', 'استجازه': 'TMP-S-00004', 'أخذ': 'TMP-S-00008', 'لازم': 'TMP-S-00014',
           'قرأ': 'TMP-S-00025', 'تفقه': 'TMP-S-00032', 'حضر': 'TMP-S-00028'}


def method_of(how):
    """«وأخذ عنه» and «أخذ» are the same way of learning: the first word without «و» or «ف» decides."""
    w = how.split()[0]
    return METHODS.get(how) or METHODS.get(w) or (METHODS.get(w[1:]) if w[0] in 'وف' else None)


def rel_class(t):
    return 'identity' if t == 'possible_identity' else 'kin' if t in KIN else 'scholarly' if t == 'teacher' else 'social'


def load_json(p, default=None):
    if p and os.path.exists(p):
        return json.load(open(p, encoding='utf-8'))
    return default


def date_of(it):
    d = {}
    if 'ah' in it:
        d['ah'] = it['ah']
    elif 'ah_range' in it:
        d['notBefore'], d['notAfter'] = it['ah_range']
    if it.get('century') == 'assumed':
        d['century'] = 'assumed'
    if it.get('date_cert'):
        d['cert'] = it['date_cert']
    return d


def month_of(it):
    return {k: it[k] for k in ('m', 'd', 'weekday') if k in it}


def in_law(r):
    """«صهر» of an unknown kind: a relative, and the note says that the tie is by marriage (WK 2026-12-30)."""
    if r.get('subtype') == 'relative' and re.search('صهر|صاهر', r.get('phrase') or '') and not r.get('note'):
        r['note'] = {'ja': IN_LAW}; r.pop('cert', None)


IN_LAW = '姻戚。婿・岳父・義兄弟などのどれかは、本文からは決まらない'


CLAIM = '被伝者の言い分。著者は信じていない'


def final_person(rid, n, main, aside, verdicts, over):
    """(status, ref, cert, how) for person mention n. status: identified / not_found / undetermined / dropped."""
    key = f'{rid}.m{n}'
    o = over.get(key, {})
    if o.get('drop'):
        return 'dropped', None, None, 'override'
    if o.get('ref') and f'm{n}' in aside:
        return 'identified', o['ref'], o.get('cert', 'medium'), 'manual'
    if f'm{n}' in aside:
        why, ref = aside[f'm{n}']
        return ('identified', ref, 'high', 'convention') if ref else ('dropped', None, None, why)
    m = main.get(f'm{n}')
    v = verdicts.get(key)
    if o.get('ref') and not v:
        return 'identified', o['ref'], o.get('cert', 'medium'), 'manual'
    if v:
        d = v['decision']
        if d == 'other':
            return 'identified', v['id'], o.get('cert', 'medium'), 'reviewed'
        if d in ('out_of_scope', 'not_person'):
            return 'dropped', None, None, 'reviewed: ' + d
        if d in ('undetermined', 'not_found'):
            return d, None, None, 'reviewed'
        # accept: the machine's answer stands
        if m and m.get('verdict') == 'identified':
            return 'identified', m['id'], o.get('cert', m.get('certainty')), 'reviewed'
        if m and m.get('registry_id') and m.get('verdict') == 'not_found':      # no life of his own, but a row of the registry
            return 'identified', m['registry_id'], o.get('cert', m.get('certainty') or 'medium'), 'reviewed'
        return (m or {}).get('verdict', 'undetermined'), None, None, 'reviewed'
    if not m:
        return 'undetermined', None, None, 'no answer'
    if m['verdict'] == 'identified':
        return 'identified', m['id'], m.get('certainty'), 'machine'
    if m['verdict'] == 'not_found' and m.get('registry_id'):
        return 'identified', m['registry_id'], m.get('certainty') or 'medium', 'machine'
    if m['verdict'] in ('extraction_error', 'out_of_scope'):
        return 'dropped', None, None, 'machine: ' + m['verdict']
    return m['verdict'], None, None, 'machine'


def build(rid, inp, ext, main, aside, ents, verdicts, everdicts, over, known, klass, rverdicts, ja, uid, prov):
    text = inp['text']
    items = [dict(it) for it in ext['items']]
    for it in items:                        # a word that is another kind of thing, or belongs to the birth or death
        o = over.get(f"{rid}.m{it['n']}", {})
        it.update({k: o[k] for k in ('kind', 'of', 'type', 'role', 'd', 'ah', 'ah_range', 'century', 'm', 'years', 'date_cert', 'by', 'speaker', 'unsure') if k in o})
        for k in [k for k, v in it.items() if v is None]:      # null in a correction takes the value away
            del it[k]
        if it.get('role') in ('burial', 'funeral') and it['kind'] in ('place', 'institution') and 'of' not in it:
            it['of'] = 'death'
    rels = [dict(r) for r in ext.get('relations') or []]
    by_n = {it['n']: it for it in items}
    spans, flags = raw_spans(text, items)
    span = {}
    report = []
    for it, sp, fl in zip(items, spans, flags):
        if sp is None:
            report.append((rid, f"m{it['n']}", 'not_in_text', it['quote'])); continue
        span[it['n']] = sp
    for it in items:                        # words that the extraction cut too short: found again in the whole text
        w = over.get(f"{rid}.m{it['n']}", {}).get('widen')
        if w:
            p = text.find(w)
            if p < 0:
                raise SystemExit(f"{rid}.m{it['n']}: «{w}» is not in the text")
            if it['quote'].strip() not in w and w not in it['quote'] and not over[f"{rid}.m{it['n']}"].get('quote'):
                raise SystemExit(f"{rid}.m{it['n']}: «{w}» is widened from «{it['quote']}»: another item?")
            span[it['n']] = (p, p + len(w))
        if it['kind'] == 'year' and it['n'] in span:            # the tag of a year begins at «سنة», not at «في»
            s, e = span[it['n']]
            if re.match(r'في سنة ', text[s:e]):
                span[it['n']] = (s + 3, e)
    # overrides of the marked words
    for it in items:
        o = over.get(f"{rid}.m{it['n']}", {})
        if o.get('quote') and it['n'] in span:
            s, e = span[it['n']]
            p = text.find(o['quote'], s, e)
            if p < 0:
                raise SystemExit(f"{rid}.m{it['n']}: override «{o['quote']}» is not inside «{text[s:e]}»")
            span[it['n']] = (p, p + len(o['quote']))
        elif it['n'] in span:
            s, e = span[it['n']]
            span[it['n']] = (s + trim(text[s:e], it['kind']), e)
        if o.get('flip'):
            for r in rels:
                if it['n'] in (r['a'], r['b']) and r['type'] != 'source':
                    r['a'], r['b'] = r['b'], r['a']
        if o.get('relation_type'):               # the type only; the relation keeps its place and its key
            for r in rels:
                if it['n'] in (r['a'], r['b']) and r['type'] != 'source':
                    r['type'] = o['relation_type']
        if 'relations' in o:
            rels = [r for r in rels if it['n'] not in (r['a'], r['b'])] + [dict(r) for r in o['relations']]
    # one item that names several places («between A and B»): the first keeps the number, the others get new ones
    for it in list(items):
        o = over.get(f"{rid}.m{it['n']}", {})
        if o.get('parts') and it['n'] in span:
            (s, e), at_ = span[it['n']], items.index(it)
            for i, part in enumerate(o['parts']):
                p = text.find(part['quote'], s, e)
                if p < 0:
                    raise SystemExit(f"{rid}.m{it['n']}: part «{part['quote']}» is not inside «{text[s:e]}»")
                new = it if i == 0 else dict(it, n=max(x['n'] for x in items) + 1)
                new['quote'] = part['quote']; span[new['n']] = (p, p + len(part['quote']))
                new['_ref'] = part.get('ref')
                if i:
                    items.insert(at_ + i, new); by_n[new['n']] = new
    whole = over.get(rid + '.rec', {})
    for x in whole.get('add') or []:            # a word the extraction did not mark
        hit = re.search(r'(?<![\u0621-\u064A])' + re.escape(x['quote']) + r'(?![\u0621-\u064A])', text)   # whole words: «مني» is also in «اليمني»
        p = hit.start() if hit else -1
        if p < 0:
            raise SystemExit(f"{rid}: added «{x['quote']}» is not in the text")
        items.append(dict(x)); by_n[x['n']] = items[-1]; off = x['quote'].find(x['only']) if x.get('only') else 0      # «باشر» of the word «وباشر»
        span[x['n']] = (p + off, p + off + len(x.get('only') or x['quote']))
    if whole.get('relations'):
        rels = [dict(r) for r in whole['relations']]
    rels += [dict(r, _added=True) for r in whole.get('relations_add') or []]          # at the end: the keys r1, r2 … do not move
    ent = {e['n']: e for e in ents}
    # --- mentions
    mentions, persons, dropped, local = [], [], set(), {}
    for it in items:
        n, kind = it['n'], it['kind']
        if n not in span or over.get(f'{rid}.m{n}', {}).get('skip'):
            dropped.add(n); continue
        s, e = span[n]
        quote = text[s:e]
        m = {'id': f'm{n}', 'kind': kind, 'quote': quote}
        p = over.get(f'{rid}.m{n}', {}).get('p', proclitics(quote, kind, known))
        nq = norm_ar(quote, p)
        if kind == 'person':
            st, ref, cert, how = final_person(rid, n, main, aside, verdicts, over)
            if how == 'machine: out_of_scope' and any(n in (r['a'], r['b']) and r['type'] != 'source' for r in rels):
                x = main[f'm{n}']                   # outside the book, but tied to someone in the life: he stays, by his registry row or by name
                st, ref, cert = ('identified', x['registry_id'], x.get('certainty') or 'medium') if x.get('registry_id') else ('not_found', None, None)
            report.append((rid, f'm{n}', 'person:' + st, how + ('' if not ref else ' ' + ref)))
            if st == 'dropped':
                dropped.add(n); continue
            if st == 'identified':
                m['ref'] = ref
                if cert and cert != 'high':
                    m['cert'] = cert
            else:
                # one local person per distinct wording of an override note, else per mention
                same = over.get(f'{rid}.m{n}', {}).get('same_as')
                pid = local.get(same) if same else None
                if not pid:
                    pid = f'p{len(persons) + 1}'
                    persons.append({'id': pid, 'label': over.get(f'{rid}.m{n}', {}).get('label', quote), 'for': [f'm{n}'], 'status': st})
                else:
                    next(x for x in persons if x['id'] == pid)['for'].append(f'm{n}')
                local[f'm{n}'] = pid
                m['ref'] = f'{rid}#{pid}'
        elif kind in ('office', 'place', 'work', 'institution'):
            x = ent.get(n)
            v = everdicts.get(f'{rid}.n{n}')
            ref = place = None
            if x:
                ref, place = x.get('ref'), x.get('place')
                if x.get('verdict') in ('not_in_table', 'not_an_entity'):
                    ref = None
            if v:
                d = v['decision']
                if d == 'other':
                    ref, place = v.get('ref'), v.get('place')
                elif d in ('not_in_table', 'not_an_entity', 'unsure'):
                    ref = place = None
                if d == 'not_an_entity' or (d == 'accept' and x and x.get('verdict') == 'not_an_entity'):
                    report.append((rid, f'm{n}', kind + ':not_an_entity', 'reviewed')); dropped.add(n); continue
            elif x and x.get('verdict') == 'not_an_entity':
                report.append((rid, f'm{n}', kind + ':not_an_entity', 'machine')); dropped.add(n); continue
            o = over.get(f'{rid}.m{n}', {})
            ref, place = it.get('_ref') or (o['ref'] if 'ref' in o else ref), o.get('place') or place      # null takes a number away
            if ref:
                m['ref'] = ref
                if o.get('cert', 'high') != 'high':
                    m['cert'] = o['cert']
                elif x and x.get('certainty') == 'medium' and not v:
                    m['cert'] = 'medium'
            if kind == 'institution' and CATEGORY.get(m.get('ref')) == 'Location':      # the row of the registry decides (not the other way: al-Maʿlāt is a place in the text)
                m['kind'] = kind = 'place'
            if place:
                m['_place'] = place
            report.append((rid, f'm{n}', kind + (':linked' if ref else ':no number'), ref or ''))
        elif kind == 'year':
            m['value'] = date_of(it); century(quote, m['value'])
        elif kind == 'month':
            m['value'] = month_of(it)
        elif kind == 'age':
            m['value'] = {'years': it['years']} if 'years' in it else {}
        if nq != quote:
            m['norm'] = nq
        if it.get('unsure'):
            m['cert'] = 'low'
        if it.get('speaker') == 'quoted':
            m['speaker'] = 'quoted'
            if it.get('by') and it['by'] not in dropped:
                m['by'] = f"m{it['by']}"
        m['_p'], m['_n'] = p, n
        mentions.append(m)
    live = {m['_n'] for m in mentions}
    side = lambda x: x if isinstance(x, str) else rid if x == 0 else f'm{x}'      # a string is the number of a person whom no word names
    inside = lambda outer, kinds: [m for m in mentions if m['kind'] in kinds and m['_n'] != outer and m['_n'] in span
                                   and span[outer][0] <= span[m['_n']][0] and span[m['_n']][1] <= span[outer][1]]
    rec = {'schema': 'aind-yaml/0.1', 'id': rid, 'source': {'uid': uid},
           'sex': 'F' if inp.get('mark') == '$$' else 'M', 'name': {'full': inp['heading']}}
    # --- birth and death
    for what, key in (('birth', 'b'), ('death', 'd')):
        d = {}
        for m in mentions:
            it = by_n[m['_n']]
            if it.get('of') != what:
                continue
            if m['kind'] == 'year':
                d.setdefault('date', {}).update(m['value']); d['mention'] = m['id']
            elif m['kind'] == 'month':
                d.setdefault('date', {}).update({'month_mention': m['id'], **m['value']})
            elif m['kind'] in ('place', 'institution'):
                d.setdefault('places', []).append({'mention': m['id'], **({'role': it['role']} if it.get('role') else {})})
            elif m['kind'] == 'person':
                d.setdefault('persons', []).append({'mention': m['id'], **({'role': it['role']} if it.get('role') else {})})
        if d:
            rec[what] = {'id': key, **d}
    if persons:
        rec['persons'] = persons
    # --- relations and sources
    out_rel, out_src = [], []
    for r in rels:
        a, b = r['a'], r['b']
        if any(not isinstance(x, str) and x != 0 and x not in live for x in (a, b)):
            if r.get('_added'):          # what a person added must not vanish without a word
                raise SystemExit(f"{rid}: the added relation {r['type']} points to a mention that is not kept ({a}, {b})")
            continue
        if r['type'] == 'source':
            kind = by_n[a]['kind'] if a else None
            s = {'id': f'c{len(out_src) + 1}', 'mention': None}
            s['works' if kind == 'work' else 'persons'] = [{'mention': side(a)}]
            if b != 0:
                s['about'] = side(b)
            if r.get('neg'):                      # «وأغفله الفاسي وشيخنا»: they did not record him (WK 2026-12-29)
                s['polarity'] = 'negative'
            out_src.append(s); continue
        x = {'id': f'r{len(out_rel) + 1}', 'type': rel_class(r['type']), 'subtype': r['type'], 'active': side(a), 'passive': side(b)}
        if r.get('how'):
            if r['type'] == 'teacher' and method_of(r['how']):          # the way of learning by its number, any other words as a phrase
                x['methods'] = [method_of(r['how'])]
            else:
                x['phrase'] = r['how']
        for k in ('cert', 'note'):
            if r.get(k):
                x[k] = r[k] if k == 'cert' else {'ja': r[k]}
        if r.get('neg'):
            x['polarity'] = 'negative'
        if r.get('unsure'):
            x['cert'] = 'low'
        if r.get('claimed'):                      # «وزعم أنه … ولا اعتمد أخباره»: no certainty, a note (WK 2026-12-30)
            x['note'] = {'ja': f"{CLAIM}（{r['claimed']}）"}
        in_law(x)
        out_rel.append(x)
    # what a person decided on the relation page; the numbers are not given again, so there can be gaps
    for r in list(out_rel) + list(out_src):
        v = rverdicts.get(f"{rid}.{r['id']}")
        if not v or v['decision'] == 'unsure':
            continue
        if v['decision'] == 'delete':
            (out_rel if r in out_rel else out_src).remove(r); continue
        if v['decision'] == 'flip' or v.get('flip'):
            r['active'], r['passive'] = r['passive'], r['active']
        if v.get('type') == 'source':
            out_rel.remove(r)
            s = {'id': f"c{max([int(c['id'][1:]) for c in out_src] or [0]) + 1}", 'mention': None, 'persons': [{'mention': r['active']}]}
            if r['passive'] != rid:
                s['about'] = r['passive']
            out_src.append(s); continue
        if v.get('type'):
            r['subtype'] = v['type']; r['type'] = rel_class(v['type'])
            if v.get('phrase'):
                r['phrase'] = v['phrase']; r.pop('methods', None)
            if v['type'] == 'teacher' and r.get('phrase') and method_of(r['phrase']):
                r['methods'] = [method_of(r.pop('phrase'))]
        r.pop('cert', None)
        for k in ('cert', 'note', 'polarity'):
            if v.get(k):
                r[k] = {'ja': v[k]} if k == 'note' else v[k]
        in_law(r)
    # words left out only now: the relations have their numbers and the verdicts on them are applied, so no key moves
    out = {m['id'] for m in mentions if over.get(f"{rid}.{m['id']}", {}).get('leave_out')}
    if out:
        mentions = [m for m in mentions if m['id'] not in out]
        out_rel = [r for r in out_rel if r['active'] not in out and r['passive'] not in out]
        out_src = [c for c in out_src if not any(x['mention'] in out for x in c.get('persons', []) + c.get('works', []))]
        for x in persons:
            x['for'] = [i for i in x['for'] if i not in out]
        persons[:] = [x for x in persons if x['for']]
        if not persons:
            rec.pop('persons', None)
    # one relation told by two words («أبوه … وأبوه») is one relation; the methods are put together
    for m in mentions:                      # «قال شيخنا … اجتمعت به»: the first person inside a quotation is the man quoted
        q = next((x for x in mentions if x['id'] == f"m{by_n[m['_n']].get('by')}" and x['kind'] == 'person' and x.get('ref')), None) if m.get('speaker') == 'quoted' else None
        if q and m.get('ref') == NARRATOR and m['kind'] == 'person' and FIRST_PERSON.match(m['quote']):
            m['ref'] = q['ref']
    ends = {m['id']: m.get('ref') or m.get('same_as') or m['id'] for m in mentions}
    once = {}
    for r in list(out_rel):
        k = (r['subtype'], ends.get(r['active'], r['active']), ends.get(r['passive'], r['passive']), r.get('polarity'),
             r.get('phrase') if r['subtype'] == 'other' else None)          # «رثى» and «امتدح» for one man are two
        if k in once:
            for x in r.get('methods') or []:
                if x not in once[k].setdefault('methods', []):
                    once[k]['methods'].append(x)
            out_rel.remove(r)
        else:
            once[k] = r
    if out_rel:
        rec['relations'] = out_rel
    # dates that the extraction attached to an item
    dated = {}
    for m in mentions:
        of = by_n[m['_n']].get('of')
        if isinstance(of, int) and m['kind'] in ('year', 'month'):
            dated.setdefault(of, []).append(m)
    def date_for(n):
        d = {}
        for m in dated.get(n, []):
            if m['kind'] == 'year':
                d.update(m['value']); d['mention'] = m['id']
            else:
                d.update({'month_mention': m['id'], **m['value']})
        return d
    # --- states, events, assessments
    states, events, assess = [], [], []
    for m in mentions:
        it = by_n[m['_n']]
        if m['kind'] == 'office':
            o = over.get(f"{rid}.{m['id']}", {})
            rank = klass.get(m.get('ref')) == '軍人の位'     # a rank, not a post (class of the registry row)
            s = {'id': f's{len(states) + 1}', 'type': 'rank' if rank or it.get('type') == 'rank' else 'office', 'mention': m['id']}
            for key in ('persons', 'groups', 'orgs', 'holder', 'places'):      # whom he served, whom he led, where, who held it
                if o.get(key):
                    s[key] = o[key]
            if it.get('served') in live and not s.get('persons'):
                s['persons'] = [{'mention': side(it['served']), 'role': 'served'}]
            if it.get('led') and not s.get('groups'):
                s['groups'] = [{'label': it['led'], 'role': 'led'}]
            h = it.get('holder')
            if h is not None:
                hs = [x for x in (h if isinstance(h, list) else [h]) if x == 0 or x in live]
                if hs and hs != [0]:
                    s['holder'] = [{'ref': rid} if x == 0 else {'mention': side(x)} for x in hs]
            if m.get('_place') and CATEGORY.get(m['_place']) == 'Institution':
                s.setdefault('orgs', [{'ref': m['_place']}])
            elif m.get('_place'):
                s['places'] = [{'ref': m['_place']}]
            d = date_for(m['_n'])
            if d:
                s['dates'] = [d]
            if o.get('dates_add'):
                s['dates'] = (s.get('dates') or []) + o['dates_add']
            states.append(s)
        elif m['kind'] == 'event' and re.match(r'(?:حتى |إلى أن )?[وف]?(?:بها )?(?:مات|توفي)(?: ب\S+(?: \S+)?)?(?: (?:في )?سنة .*)?$', m['quote']) and 'طاعون' not in m['quote']:
            m['_gone'] = True                          # a death is told by `death`, not by an event
        elif m['kind'] == 'event':
            e = {'id': f'e{len(events) + 1}', 'type': it.get('type') or 'other', 'mention': m['id']}
            if it.get('neg'):
                e['polarity'] = 'negative'
            d = date_for(m['_n'])
            if d:
                e['date'] = d
            for key, kinds in (('persons', ('person',)), ('places', ('place',)), ('orgs', ('institution',)), ('works', ('work',))):
                got = inside(m['_n'], kinds)
                if got:
                    e[key] = [{'mention': x['id'], **({'role': by_n[x['_n']]['role']} if key in ('places', 'orgs') and by_n[x['_n']].get('role') else {})}
                              for x in got]
            events.append(e)
        elif m['kind'] == 'assessment':
            v = {'id': f'v{len(assess) + 1}', 'mention': m['id']}
            if m.get('by'):
                v['assessor'] = m['by']
            assess.append(v)
    for key, val in (('states', states), ('events', events), ('assessments', assess), ('sources', out_src)):
        if val:
            rec[key] = val
    join_dates({k: v for k, v in rec.items() if k != 'mentions'})
    notes = []
    for n in sorted(dropped):
        if n in span and by_n[n]['kind'] == 'person' and not over.get(f'{rid}.m{n}', {}).get('skip'):
            notes.append({'type': 'left_out', 'text': f"«{text[span[n][0]:span[n][1]]}» (item {n}) is not kept as a person mention"})
    for k, o in over.items():
        if k.startswith(rid + '.') and o.get('note'):
            notes.append({'type': 'review', 'for': k.split('.')[1], 'lang': 'ja', 'text': o['note']})
    if notes:
        rec['notes'] = notes
    mentions = [m for m in mentions if not m.get('_gone')]
    for m in mentions:
        if m.get('value') == {}:
            del m['value']
    # a person and his book in one phrase («ذكره المقريزي في عقوده») are one source
    where = {m['id']: span[m['_n']] for m in mentions}
    for c in list(rec.get('sources') or []):
        for m in mentions:
            if c.get('persons') and not c.get('works') and m['kind'] == 'work' and c['persons'][0]['mention'] in where:
                gap = text[where[c['persons'][0]['mention']][1]:span[m['_n']][0]]
                if gap in (' في ', ' ف', ' '):
                    c['works'] = [{'mention': m['id']}]
                    rec['sources'] = [x for x in rec['sources'] if x is c or x.get('works') != c['works'] or x.get('persons')]
    # what a correction sets as a whole (the name of the heading, a death known only as «after»)
    for k, v in (whole.get('set') or {}).items():
        rec[k] = {**(rec.get(k) or {}), **v}
    # the father whom the heading names («هاشم بن قاسم بن خليفة …»): by rule, no model
    fa = whole.get('father')
    chain = fa.get('phrase') if fa and fa.get('phrase') else father_chain(rec['name']['full'])
    kin_of = [(r['subtype'], r['active'], r['passive']) for r in rec.get('relations') or []]
    if chain and fa != 'none' and not NO_FATHERS and not any((t == 'father' and p == rid) or (t == 'son' and a == rid) for t, a, p in kin_of):
        nr = f"r{max([int(r['id'][1:]) for r in rec.get('relations') or []] or [0]) + 1}"
        r = {'id': nr, 'type': 'kin', 'subtype': 'father'}
        if fa and fa.get('ref'):
            r['active'] = fa['ref']
        else:
            np = f"p{max([int(x['id'][1:]) for x in rec.get('persons') or []] or [0]) + 1}"
            rec.setdefault('persons', []).append({'id': np, 'label': chain, 'for': [nr], 'status': 'heading'})
            r['active'] = f'{rid}#{np}'
        r.update({'passive': rid, 'phrase': chain, 'trigger': 'rule'})
        if fa and fa.get('note'):
            r['note'] = {'ja': fa['note']}
        rec.setdefault('relations', []).append(r)
    # --- text with tags
    words = [(mt.start(), mt.end()) for mt in re.finditer(r'\S+', text)]
    at = {}
    for m in mentions:
        s, e = span[m['_n']]
        ws = [i for i, (a, b) in enumerate(words) if a < e and b > s]
        first = ws[0]
        p = m['_p'] if words[first][0] == s else min(s - words[first][0], 9)
        at.setdefault(first, []).append((-len(ws), m['_n'], f"@{LETTER[m['kind']]}{p}{len(ws)}[{m['id']}] "))
    body, last = [], 0
    for i, (a, b) in enumerate(words):
        body.append(text[last:a])
        for _, _, tag in sorted(at.get(i, [])):
            body.append(tag)
        body.append(text[a:b]); last = b
    body.append(text[last:])
    body = ''.join(body)
    if TAG.sub('', body) != text:
        raise SystemExit(f'{rid}: the text does not come back when the tags are taken out')
    order = ('id', 'kind', 'quote', 'norm', 'ref', 'cert', 'value', 'speaker', 'by')
    rec['mentions'] = [{k: m[k] for k in order if k in m} for m in mentions]
    if ja.get(rid):
        rec['translation'] = {'ja': ja[rid]}
    rec['provenance'] = prov
    return rec, body, report


def dump(rec):
    import yaml
    return yaml.safe_dump(rec, allow_unicode=True, sort_keys=False, width=1000)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('batch'); ap.add_argument('out')
    ap.add_argument('--verdicts'); ap.add_argument('--entity-verdicts'); ap.add_argument('--overrides'); ap.add_argument('--entity-overrides')
    ap.add_argument('--review'); ap.add_argument('--relation-verdicts'); ap.add_argument('--relation-resolutions')
    ap.add_argument('--translations'); ap.add_argument('--manual-extract'); ap.add_argument('--reference-targets')
    ap.add_argument('--label', default='H'); ap.add_argument('--run', default='HL_S')
    ap.add_argument('--corpus', default=os.path.join(HERE, '..', '..', '0__DawForAIND_renumbered_B54_split20260905.txt'))
    ap.add_argument('--registry', default=os.path.join(HERE, '..', '..', 'authority', 'entities_registry.tsv'))
    ap.add_argument('--no-fathers', action='store_true'); ap.add_argument('--only', help='a list of ids: leave the other lives of the batch out')
    a = ap.parse_args()
    global NO_FATHERS
    NO_FATHERS = a.no_fathers
    only = set(open(a.only, encoding='utf-8').read().split()) if a.only else None
    verdicts = load_json(a.verdicts, {}); everdicts = load_json(a.entity_verdicts, {})
    over = load_json(a.overrides, {})
    for k, o in load_json(a.entity_overrides, {}).items():
        over[k] = {**over.get(k, {}), **o}
    ja = load_json(a.translations, {})
    uid, head = {}, {}
    for line in open(a.corpus, encoding='utf-8'):
        mt = re.match(r'###\$(AIND-D\d+[a-z]?) \| (\d+)\$#', line)
        if mt:
            uid[mt.group(1)] = mt.group(2)
    known, klass = set(), {}
    rverdicts = {**load_json(a.relation_verdicts, {}), **load_json(a.relation_resolutions, {})}
    for k, o in load_json(a.review, {}).items():          # what the independent review found, on top of everything else
        if k.startswith('AIND-') and k.count('.') == 1:
            part = k.split('.')[1]
            if part[0] in 'rc' and part != 'rec':
                rverdicts[k] = o; continue
            old = over.setdefault(k, {})
            if part == 'rec':
                for x in o.get('add') or []:
                    if x.get('ref') and x['kind'] == 'person':
                        over.setdefault(f"{k[:-4]}.m{x['n']}", {}).update({'ref': x['ref'], 'cert': x.get('cert', 'high')})
                    elif x['kind'] != 'person':
                        over.setdefault(f"{k[:-4]}.m{x['n']}", {}).update({y: x[y] for y in ('ref', 'cert', 'place', 'persons', 'orgs', 'holder') if y in x})
                old['add'] = (old.get('add') or []) + (o.get('add') or [])
                old.update({y: v for y, v in o.items() if y != 'add'})
            else:
                old.update(o)
    if os.path.exists(a.registry):
        for r in csv.DictReader(open(a.registry, encoding='utf-8'), delimiter='\t'):
            klass[r['id']] = r['class']; CATEGORY[r['id']] = r['category']
            for w in [r['label_ar']] + (r['variants'] or '').split('|'):
                if w.strip():
                    known.add(light(w.strip().split()[0]))
    aside = {}
    p = os.path.join(a.batch, 'identify', 'set_aside.tsv')
    if os.path.exists(p):
        for row in csv.reader(open(p, encoding='utf-8'), delimiter='\t'):
            if len(row) >= 3:
                aside.setdefault(row[0], {})[row[1]] = (row[2], row[3] if len(row) > 3 and row[3] else None)
    os.makedirs(os.path.join(a.out, 'meta'), exist_ok=True); os.makedirs(os.path.join(a.out, 'text'), exist_ok=True)
    report, done, skipped = [], 0, []
    for f in sorted(glob.glob(os.path.join(a.batch, 'inputs', '*.json'))):
        rid = os.path.basename(f)[:-5]
        if only and rid not in only:
            continue
        inp = json.load(open(f, encoding='utf-8'))
        ex = load_json(os.path.join(a.batch, 'extract', a.label, rid + '.json'))
        if not ex or not isinstance(ex.get('answer'), dict) or 'items' not in ex['answer']:
            man = load_json(os.path.join(a.manual_extract, rid + '.json')) if a.manual_extract else None
            if not man:
                skipped.append((rid, 'no usable extraction')); continue
            ex = {'answer': man, 'provenance': {'model_reported': man.get('by', 'manual'), 'guideline': 'by hand', 'date': man.get('date')}}
        run = load_json(os.path.join(a.batch, 'identify', 'runs', a.run, rid + '.json'), {})
        main_ = {r['mention']: r for r in ((run.get('answer') or {}).get('results') or [])}
        ents = load_json(os.path.join(a.batch, 'entities_final', rid + '.json'), [])
        inp['heading'] = heading_of(inp['text'])
        prov = {'created_by': 'tools/pipeline/assemble.py',
                'extraction': {k: ex['provenance'].get(k) for k in ('model_reported', 'guideline', 'date', 'commit')},
                'identification': {'run': a.run, **({'cascade': run.get('cascade')} if run.get('cascade') else {}),
                                   **({k: run['provenance'].get(k) for k in ('model_reported', 'date') if run.get('provenance')})},
                **({'judge': ex['provenance']['judge']} if ex['provenance'].get('judge') else {}),
                'reviewed': {'persons': sorted(k.split('.')[1] for k in verdicts if k.startswith(rid + '.')),
                             'entities': sorted(k.split('.')[1] for k in everdicts if k.startswith(rid + '.'))}}
        rec, body, rep = build(rid, inp, ex['answer'], main_, aside.get(rid, {}), ents, verdicts, everdicts, over,
                               known, klass, rverdicts, ja, uid.get(rid, ''), prov)
        open(os.path.join(a.out, 'meta', rid + '.yml'), 'w', encoding='utf-8').write(dump(rec))
        open(os.path.join(a.out, 'text', rid + '.md'), 'w', encoding='utf-8').write(f'### $ {rid}\n{body}\n')
        report += rep; done += 1
    # references ($$$): the heading only; where it points to is not decided here
    p = os.path.join(a.batch, 'references.tsv')
    refs = 0
    targets = {}
    if a.reference_targets and os.path.exists(a.reference_targets):
        for r in csv.DictReader(open(a.reference_targets, encoding='utf-8'), delimiter='\t'):
            targets[r['id']] = r
    if os.path.exists(p):
        for row in csv.reader(open(p, encoding='utf-8'), delimiter='\t'):
            rid, text = row[0], row[1]
            tgt = targets.get(rid, {})
            rec = {'schema': 'aind-yaml/0.1', 'id': rid, 'entry': {'type': 'reference', 'subtype': 'LIMBO'},
                   'source': {'uid': uid.get(rid, '')}, 'name': {'full': text.split(' . ')[0].rstrip(' .،')},
                   'notes': [{'type': 'reference', 'target': tgt.get('target') or None,
                              **({'cert': tgt['cert']} if tgt.get('cert') and tgt['cert'] != 'high' else {}),
                              'text': text + (' — ' + tgt['basis'] if tgt.get('basis') else '')}],
                   'provenance': {'created_by': 'tools/pipeline/assemble.py'}}
            open(os.path.join(a.out, 'meta', rid + '.yml'), 'w', encoding='utf-8').write(dump(rec))
            open(os.path.join(a.out, 'text', rid + '.md'), 'w', encoding='utf-8').write(f'### $ {rid}\n{text}\n')
            refs += 1
    with open(os.path.join(a.out, 'report.tsv'), 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh, delimiter='\t'); w.writerows(report)
        w.writerows((rid, '', 'skipped', why) for rid, why in skipped)
    print(f'{done} biographies, {refs} references, {len(skipped)} skipped: {skipped}')


if __name__ == '__main__':
    main()
