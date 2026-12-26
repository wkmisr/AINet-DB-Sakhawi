#!/usr/bin/env python3
"""Offline test of make_inputs.py and extract_to_mentions.py. The text and the answer are made up; only the
record ID is real (the pre-search needs a place in the book). No network.

  python3 -I tools/pipeline/test_pipeline.py
"""
import os, sys, json, subprocess, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
REC = 'AIND-D00002'
TEXT = 'زيد بن عمرو الفلاني . ولد سنة ثمانين وأخذ عن الشمس الفلاني ثم عن أَبيه وسمع على الشمس الفلاني وأجاز لي ولقيه الزين الفلاني وقال الزيني'
ANSWER = {'record': REC, 'items': [
    {'n': 1, 'kind': 'year', 'quote': 'سنة ثمانين', 'ah': 880, 'of': 'birth'},
    {'n': 2, 'kind': 'person', 'quote': 'الشمس الفلاني'},
    {'n': 3, 'kind': 'person', 'quote': 'ابيه'},                      # the text has «أَبيه»
    {'n': 4, 'kind': 'person', 'quote': 'الشمس الفلاني'},              # the second occurrence
    {'n': 5, 'kind': 'person', 'quote': 'لي', 'who': 'narrator'},
    {'n': 6, 'kind': 'person', 'quote': 'الزين الفلاني'},
    {'n': 7, 'kind': 'person', 'quote': 'ليس في النص'},
    {'n': 8, 'kind': 'person', 'quote': 'الزيني', 'speaker': 'quoted'}],
    'relations': [{'a': 2, 'type': 'teacher', 'b': 0, 'how': 'أخذ'}, {'a': 3, 'type': 'father', 'b': 0},
                  {'a': 0, 'type': 'teacher', 'b': 5}, {'a': 6, 'type': 'companion', 'b': 3, 'unsure': True}]}


def run(*a):
    r = subprocess.run([sys.executable, '-I', *a], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout


with tempfile.TemporaryDirectory() as d:
    lst = os.path.join(d, 'list.txt')
    open(lst, 'w').write(f'{REC}_000000000000.xml\nAIND-D99999\n')
    out = run(os.path.join(HERE, 'make_inputs.py'), lst, d)
    assert 'NOT IN THE CORPUS' in out and os.path.exists(os.path.join(d, 'inputs', REC + '.json')), out
    inp = json.load(open(os.path.join(d, 'inputs', REC + '.json'), encoding='utf-8'))
    assert inp['text'] and inp['mark'] in ('$', '$$'), inp['mark']
    print('inputs ok')

    inp['text'] = TEXT                                   # from here on, the made-up text
    json.dump(inp, open(os.path.join(d, 'inputs', REC + '.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    os.makedirs(os.path.join(d, 'extract'))
    json.dump({'record': REC, 'answer': ANSWER}, open(os.path.join(d, 'extract', REC + '.json'), 'w', encoding='utf-8'),
              ensure_ascii=False)
    out = run(os.path.join(HERE, 'extract_to_mentions.py'), '--inputs', os.path.join(d, 'inputs'),
              '--run', os.path.join(d, 'extract'), '--out', os.path.join(d, 'identify'))
    b = json.load(open(os.path.join(d, 'identify', 'inputs', REC + '.json'), encoding='utf-8'))
    ms = {m['id']: m for m in b['mentions']}
    assert set(ms) == {'m2', 'm3', 'm4', 'm6', 'm8'}, set(ms)
    assert ms['m3']['quote'] == 'أَبيه' and ms['m3']['role'].startswith('father of the subject'), ms['m3']
    assert ms['m2']['occurrence'] == 1 and ms['m4']['occurrence'] == 2, (ms['m2'], ms['m4'])
    assert 'teacher-of the subject' in ms['m2']['role'] and '[أخذ]' in ms['m2']['role']
    assert ms['m6']['role'] == 'companion-of m3 (unsure)' and 'm6 is companion-of this person' in ms['m3']['role']
    assert ms['m8']['speaker'] == 'quoted' and ms['m8']['occurrence'] == 1, ms['m8']
    t = b['text']
    for mid, m in ms.items():
        assert f'⟦{mid}⟧{m["quote"]}⟦/{mid}⟧' in t, (mid, t)
    assert t.index('⟦m2⟧') < t.index('⟦m3⟧') < t.index('⟦m4⟧') < t.index('⟦m6⟧') < t.index('⟦m8⟧')
    assert t.replace('⟦', '<').count('<') == 10 and not b['not_marked']
    for mid in ms:
        assert mid in b['presearch']
    aside = [l.split('\t') for l in open(os.path.join(d, 'identify', 'set_aside.tsv'), encoding='utf-8').read().splitlines()]
    assert [(x[1], x[2]) for x in aside] == [('m5', 'narrator'), ('m7', 'not_in_text')], aside
    sys.path.insert(0, os.path.join(HERE, '..', 'identify', 'trial'))
    import make_input
    msg = make_input.user_message(b)
    assert 'm4 | words: «الشمس الفلاني»' in msg and 'speaker: quoted' in msg
    print('mentions ok:', out.strip())

sys.path.insert(0, HERE)
import link_entities as LE   # noqa: E402
index, lex, active = LE.load()
d = LE.link({'kind': 'place', 'quote': 'بمكة'}, index, lex)
assert d.get('ref') == 'gn:104515' and 'check' not in d, d
d = LE.link({'kind': 'office', 'quote': 'حجوبية حلب'}, index, lex)
assert d.get('ref') and d['how'].startswith('head 1/2') and d.get('check') and d.get('place'), d
assert LE.link({'kind': 'place', 'quote': 'ليس مكانا معروفا'}, index, lex) == {}
assert all(i in active for c in lex['office'].values() for i in c)
print('entities ok')

import resolve_entities as RE   # noqa: E402
cats, tab = RE.table()
assert cats['TMP-O-00065'] == 'Office' and cats['gn:104515'] == 'Location' and 'TMP-O-00002' not in cats   # a retired row is not shown
assert all(c in ('Location', 'Institution', 'Office', 'Text') for c in cats.values())
with tempfile.TemporaryDirectory() as d:
    os.makedirs(os.path.join(d, 'inputs')); os.makedirs(os.path.join(d, 'entities')); os.makedirs(os.path.join(d, 'runs', 'E')); os.makedirs(os.path.join(d, 'runs', 'S'))
    json.dump({'record': REC, 'text': 'ولي حجوبية حلب ثم مات بمكة وكان القاهري بها'}, open(os.path.join(d, 'inputs', REC + '.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    items = [{'n': 1, 'kind': 'office', 'quote': 'حجوبية حلب'}, {'n': 2, 'kind': 'place', 'quote': 'بمكة'}, {'n': 3, 'kind': 'place', 'quote': 'القاهري'}, {'n': 4, 'kind': 'place', 'quote': 'بها'}]
    ents = [dict(it, **LE.link(it, index, lex)) for it in items]
    json.dump(ents, open(os.path.join(d, 'entities', REC + '.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    run('-c', 'import sys; sys.path.insert(0, %r); sys.argv=["x","make","--inputs",%r,"--entities",%r,"--out",%r]; import resolve_entities as R; R.main()'
        % (HERE, os.path.join(d, 'inputs'), os.path.join(d, 'entities'), os.path.join(d, 'open')))
    inp = json.load(open(os.path.join(d, 'open', REC + '.json'), encoding='utf-8'))
    assert [it['n'] for it in inp['items']] == [1, 3, 4] and 'dictionary' in inp['items'][0], inp['items']     # مكة is linked: not sent
    good = {'record': REC, 'results': [{'n': 1, 'verdict': 'id', 'id': 'TMP-O-00065', 'place': 'gn:170063', 'certainty': 'high'},
                                       {'n': 3, 'verdict': 'not_an_entity', 'note': 'nisba'}, {'n': 4, 'verdict': 'not_an_entity', 'note': 'pronoun for Mecca'}]}
    assert RE.check(good, inp, cats) == [], RE.check(good, inp, cats)
    bad = {'record': REC, 'results': [{'n': 1, 'verdict': 'id', 'id': 'gn:104515', 'certainty': 'high'}, {'n': 3, 'verdict': 'id', 'id': 'Q1', 'certainty': 'sure'},
                                      {'n': 3, 'verdict': 'not_in_table'}]}
    pr = RE.check(bad, inp, cats)
    assert len(pr) == 6, pr    # wrong category; not in the table; certainty; n 3 twice; n 4 missing; note missing
    other = json.loads(json.dumps(good)); other['results'][0].update(id='TMP-O-00066'); other['results'][1] = {'n': 3, 'verdict': 'not_in_table', 'note': 'a place'}
    json.dump({'record': REC, 'answer': good, 'problems': []}, open(os.path.join(d, 'runs', 'E', REC + '.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    json.dump({'record': REC, 'answer': other, 'problems': []}, open(os.path.join(d, 'runs', 'S', REC + '.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    run('-c', 'import sys; sys.path.insert(0, %r); sys.argv=["x","merge","--entities",%r,"--run","E="+%r,"--run","S="+%r,"--out",%r]; import resolve_entities as R; R.main()'
        % (HERE, os.path.join(d, 'entities'), os.path.join(d, 'runs', 'E'), os.path.join(d, 'runs', 'S'), os.path.join(d, 'final')))
    fin = {x['n']: x for x in json.load(open(os.path.join(d, 'final', REC + '.json'), encoding='utf-8'))}
    assert fin[2]['by'] == 'dictionary' and 'check' not in fin[2] and fin[2]['ref'] == 'gn:104515'
    assert fin[1]['ref'] == 'TMP-O-00065' and fin[1]['place'] == 'gn:170063' and 'S answered id TMP-O-00066' in fin[1]['check'], fin[1]
    assert 'ref' not in fin[3] and fin[3]['verdict'] == 'not_an_entity' and 'S answered not_in_table' in fin[3]['check']
    assert fin[4]['check'] == 'decided by a model', fin[4]
assert 'TMP-O-00065 | حاجب' in RE.system_prompt()
print('entity resolution ok;', len(cats), 'rows,', len(RE.system_prompt()), 'characters of system prompt')
