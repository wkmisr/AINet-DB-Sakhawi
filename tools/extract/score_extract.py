#!/usr/bin/env python3
"""Score extraction runs against the annotators' extractions of the gold forms, by position in the text.

  python3 -I score_extract.py --inputs INPUTS --out OUTDIR --gold wk=FORM.xlsx --gold a=FORM.xlsx --gold b=FORM.xlsx \
          --run H=runs/H --run S=runs/S … [--prices ../identify/trial/prices.json] [--corpus-chars 7500000]

How it counts
- Every annotator row and every model item is placed in the text of the input (locate.py; normalized comparison).
- Gold units: rows of the same kind by different annotators whose positions overlap are one unit. A unit's support
  is the number of annotators who have it. References: any (support >= 1), maj (>= 2), all (every annotator of that
  sheet, at least two), and each annotator alone.
- A model item matches a unit of the same kind when their positions overlap (boundaries need not agree).
  Recall = units of the reference matched / units of the reference. Precision = model items that match a unit of the
  reference / model items. `*_anykind` ignores the kind on both sides (shows confusion between kinds).
- `place+institution` scores the two kinds as one (the forms have no kind for institutions). Precision against one
  annotator counts the model's items only in the biographies that annotator did.
- A biography whose run failed or gave no usable answer has no model items: its gold units count as missed.
- The gold forms have no kind for months and days. If no annotator row maps to `month`, the model's month items
  are left out of the ALL line (their own line shows how many there are and how many lie on a gold row of any kind).
- Relations and the attributes of items (year values, speaker, event type) are not scored here; relations are counted.

Writes tables without any text of the biographies: scores.tsv, per_record.tsv, humans.tsv, kinds.tsv, cost.tsv,
relations.tsv. review_local.tsv lists the missed units and unmatched items WITH their quotes: it stays on the
machine that holds the forms and is not for the repository.
"""
import os, sys, re, json, glob, argparse, collections, itertools, csv
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'identify', 'gold'))
sys.path.insert(0, os.path.join(HERE, '..', 'identify', 'trial'))
from locate import locate_items, norm_with_map           # noqa: E402

KINDS = ['person', 'place', 'institution', 'year', 'month', 'office', 'work', 'event', 'assessment']
MERGED = {'place+institution': ('place', 'institution')}     # the forms have no kind for institutions: annotators wrote them as places
GOLD_KIND = [('人物評', 'assessment'), ('評', 'assessment'), ('人物', 'person'), ('人名', 'person'), ('地名', 'place'), ('場所', 'place'),
             ('施設', 'institution'), ('年', 'year'), ('日付', 'year'), ('月', 'month'), ('官職', 'office'), ('職業', 'office'), ('身分', 'office'),
             ('著作', 'work'), ('書名', 'work'), ('出来事', 'event')]


def map_kind(raw):
    for head, k in GOLD_KIND:
        if raw.startswith(head):
            return k
    return None


def overlap(a, b):
    return a[0] < b[1] and b[0] < a[1]


def gold_units(text, forms, record):
    """-> units [{'kind','spans':[(who,span,quote)],'who':set}], annotators of this record, raw kind counts, unlocated count"""
    import align_gold
    nt, _ = norm_with_map(text)
    used = collections.defaultdict(set)
    rows, annotated, raw, unloc = [], [], collections.Counter(), 0
    for who, sheets in forms.items():
        sh = next((d for d in sheets.values() if d['rid'] == record), None)
        if not sh or not sh['rows']:
            continue
        annotated.append(who)
        for row in sh['rows']:
            k = map_kind(row['kind']); raw[(row['kind'], k or '', who)] += 1
            if not k:
                continue
            loc = align_gold.locate(nt, row, used)
            if loc is None:
                unloc += 1; continue
            rows.append({'who': who, 'kind': k, 'span': loc[:2], 'quote': row['quote']})
    par = list(range(len(rows)))

    def f(i):
        while par[i] != i:
            par[i] = par[par[i]]; i = par[i]
        return i
    for i, j in itertools.combinations(range(len(rows)), 2):
        if rows[i]['who'] != rows[j]['who'] and rows[i]['kind'] == rows[j]['kind'] and overlap(rows[i]['span'], rows[j]['span']):
            par[f(i)] = f(j)
    groups = collections.defaultdict(list)
    for i, r in enumerate(rows):
        groups[f(i)].append(r)
    units = [{'kind': g[0]['kind'], 'rows': g, 'who': {r['who'] for r in g}} for g in groups.values()]
    return units, annotated, raw, unloc


def in_ref(u, ref, annotated):
    if ref == 'any':
        return True
    if ref == 'maj':
        return len(u['who']) >= 2
    if ref == 'all':
        return len(annotated) >= 2 and u['who'] == set(annotated)
    return ref in u['who']


def pct(a, b):
    return f'{a / b:.3f}' if b else ''


def usage_cost(provider, model, usage, prices):
    from silver import cost
    tot = collections.Counter()
    for u in usage or []:
        if provider == 'openai':
            d = u.get('input_tokens_details') or {}
            cr, cw = d.get('cached_tokens', 0), d.get('cache_write_tokens', 0)
            tot.update(fresh=u.get('input_tokens', 0) - cr - cw, cr=cr, cw=cw, out=u.get('output_tokens', 0))
        elif provider == 'anthropic':
            tot.update(fresh=u.get('input_tokens', 0), cr=u.get('cache_read_input_tokens', 0),
                       cw=u.get('cache_creation_input_tokens', 0), out=u.get('output_tokens', 0))
        else:
            cr = u.get('cachedContentTokenCount', 0)
            tot.update(fresh=u.get('promptTokenCount', 0) - cr, cr=cr, cw=0,
                       out=u.get('candidatesTokenCount', 0) + u.get('thoughtsTokenCount', 0))
    return tot, cost(provider, model, usage, prices)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--inputs', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--gold', action='append', required=True, help='NAME=FORM.xlsx (repeat)')
    ap.add_argument('--run', action='append', required=True, help='LABEL=DIR (repeat)')
    ap.add_argument('--prices', default=os.path.join(HERE, '..', 'identify', 'trial', 'prices.json'))
    ap.add_argument('--corpus-chars', type=int, default=7500000)
    a = ap.parse_args()
    import align_gold
    os.makedirs(a.out, exist_ok=True)
    inputs = {d['record']: d for d in (json.load(open(f, encoding='utf-8')) for f in sorted(glob.glob(os.path.join(a.inputs, 'AIND-D*.json'))))}
    forms = {s.split('=', 1)[0]: align_gold.read(s.split('=', 1)[1], s.split('=', 1)[0]) for s in a.gold}
    runs = {s.split('=', 1)[0]: {d['record']: d for d in (json.load(open(f, encoding='utf-8'))
            for f in sorted(glob.glob(os.path.join(s.split('=', 1)[1], 'AIND-D*.json'))))} for s in a.run}
    prices = json.load(open(a.prices, encoding='utf-8'))
    whos = list(forms)
    refs = ['any', 'maj', 'all'] + whos

    gold, rawkinds, unloc_total = {}, collections.Counter(), 0
    for rid, inp in inputs.items():
        units, annotated, raw, unloc = gold_units(inp['text'], forms, rid)
        gold[rid] = (units, annotated); rawkinds.update(raw); unloc_total += unloc

    # the annotators against each other
    with open(os.path.join(a.out, 'humans.tsv'), 'w', encoding='utf-8') as fh:
        fh.write('pair\tkind\tn_first\tn_second\tboth\tF1\trecords\n')
        for w1, w2 in itertools.combinations(whos, 2):
            for k in KINDS + ['ALL']:
                n1 = n2 = both = recs = 0
                for rid, (units, annotated) in gold.items():
                    if w1 not in annotated or w2 not in annotated:
                        continue
                    recs += 1
                    for u in units:
                        if k != 'ALL' and u['kind'] != k:
                            continue
                        n1 += w1 in u['who']; n2 += w2 in u['who']; both += (w1 in u['who'] and w2 in u['who'])
                fh.write(f"{w1}-{w2}\t{k}\t{n1}\t{n2}\t{both}\t{pct(2 * both, n1 + n2)}\t{recs}\n")
    with open(os.path.join(a.out, 'kinds.tsv'), 'w', encoding='utf-8') as fh:
        fh.write('kind_in_form\tscored_as\tannotator\trows\n')
        for (raw, k, who), n in sorted(rawkinds.items()):
            fh.write(f"{raw}\t{k or 'NOT SCORED'}\t{who}\t{n}\n")
        fh.write(f"(rows of scored kinds not found in the text)\t\t\t{unloc_total}\n")

    score_rows, rec_rows, review, cost_rows, rel_rows = [], [], [], [], []
    for label, run in runs.items():
        agg = collections.defaultdict(collections.Counter)       # kind -> counters
        tok, usd, secs, chars = collections.Counter(), 0.0, 0.0, 0
        st = collections.Counter(); rels = collections.Counter(); model = prov = ''
        for rid, inp in inputs.items():
            units, annotated = gold[rid]
            res = run.get(rid)
            ans = (res or {}).get('answer')
            items = [it for it in (ans or {}).get('items') or [] if isinstance(it, dict) and it.get('kind') in KINDS] if isinstance(ans, dict) else []
            st['records'] += 1
            if res is None:
                st['no_result'] += 1
            else:
                p = res.get('provenance') or {}
                prov, model = p.get('provider'), p.get('model_requested')
                t, c = usage_cost(prov, model, res.get('usage'), prices)
                tok.update(t); usd += c or 0; secs += res.get('seconds') or 0; chars += len(inp['text'])
                st['failed'] += bool(res.get('failure')); st['repaired'] += bool(res.get('repaired'))
                st['no_answer'] += (not res.get('failure') and not isinstance(ans, dict))
                st['problems_left'] += len([x for x in res.get('problems') or [] if not x.startswith('schema: not checked')])
                for r in (ans or {}).get('relations') or [] if isinstance(ans, dict) else []:
                    if isinstance(r, dict):
                        rels[str(r.get('type'))] += 1
            spans, flags = locate_items(inp['text'], items)
            st['not_in_text'] += flags.count('not_in_text'); st['out_of_order'] += flags.count('out_of_order')
            st['narrator_items'] += sum(1 for it in items if it.get('who') == 'narrator')
            placed = [(it, sp) for it, sp in zip(items, spans) if sp]
            gspans = [(u, r['span']) for u in units for r in u['rows']]
            per = collections.defaultdict(collections.Counter)
            for k in KINDS + list(MERGED):
                ks = MERGED.get(k, (k,))
                mk = [(it, sp) for it, sp in placed if it['kind'] in ks]
                per[k]['n_model'] = sum(1 for it in items if it['kind'] in ks)
                uk = [u for u in units if u['kind'] in ks]
                for ref in refs:
                    ur = [u for u in uk if in_ref(u, ref, annotated)]
                    # precision against one annotator counts the model's items only in the biographies that annotator did
                    per[k][f'n_{ref}'] = per[k]['n_model'] if (ref in ('any', 'maj', 'all') or ref in annotated) else 0
                    per[k][f'gold_{ref}'] = len(ur)
                    per[k][f'hit_{ref}'] = sum(1 for u in ur if any(overlap(sp, r['span']) for _, sp in mk for r in u['rows']))
                    per[k][f'ok_{ref}'] = sum(1 for _, sp in mk if any(overlap(sp, r['span']) for u in ur for r in u['rows'])) if per[k][f'n_{ref}'] else 0
                um = [u for u in uk if len(u['who']) >= 2]
                per[k]['hit_maj_anykind'] = sum(1 for u in um if any(overlap(sp, r['span']) for _, sp in placed for r in u['rows']))
                per[k]['ok_any_anykind'] = sum(1 for _, sp in mk if any(overlap(sp, gs) for _, gs in gspans))
                for u in (um if k in KINDS else []):
                    if not any(overlap(sp, r['span']) for _, sp in mk for r in u['rows']):
                        other = sorted({it['kind'] for it, sp in placed if any(overlap(sp, r['span']) for r in u['rows'])})
                        review.append((label, rid, k, 'missed', len(u['who']), ' | '.join(sorted({r['quote'] for r in u['rows']})), ','.join(other),
                                       min(r['span'][0] for r in u['rows']), max(r['span'][1] for r in u['rows'])))
                for it, sp in (mk if k in KINDS else []):
                    if not any(overlap(sp, r['span']) for u in uk for r in u['rows']):
                        other = sorted({u['kind'] for u, gs in gspans if overlap(sp, gs)})
                        review.append((label, rid, k, 'extra', 0, it['quote'], ','.join(other), sp[0], sp[1]))
                agg[k].update(per[k])
                rec_rows.append((label, rid, k, per[k]['n_model'], per[k]['gold_any'], per[k]['gold_maj'], per[k]['hit_maj'], per[k]['ok_any']))
        tot = collections.Counter()
        for k in KINDS:
            if k == 'month' and not agg[k]['gold_any']:
                continue        # the forms have no rows for months: the model's month items are shown on their own line, not in ALL
            tot.update(agg[k])
        for k, c in [(k, agg[k]) for k in KINDS + list(MERGED)] + [('ALL', tot)]:
            row = {'run': label, 'kind': k, 'n_model': c['n_model']}
            for ref in refs:
                row[f'gold_{ref}'] = c[f'gold_{ref}']; row[f'R_{ref}'] = pct(c[f'hit_{ref}'], c[f'gold_{ref}'])
                row[f'P_{ref}'] = pct(c[f'ok_{ref}'], c[f'n_{ref}'])
            row['R_maj_anykind'] = pct(c['hit_maj_anykind'], c['gold_maj']); row['P_any_anykind'] = pct(c['ok_any_anykind'], c['n_model'])
            score_rows.append(row)
        per1000 = usd / chars * 1000 if chars else 0
        cost_rows.append({'run': label, 'provider': prov, 'model': model, **{k: st[k] for k in ('records', 'no_result', 'failed', 'no_answer', 'repaired', 'problems_left', 'not_in_text', 'out_of_order', 'narrator_items')},
                          'chars': chars, 'input_fresh': tok['fresh'], 'cache_read': tok['cr'], 'cache_write': tok['cw'], 'output': tok['out'],
                          'usd': f'{usd:.4f}', 'seconds': round(secs, 1), 'usd_per_1000_chars': f'{per1000:.5f}',
                          'corpus_usd_proportional': f'{per1000 * a.corpus_chars / 1000:.0f}'})
        for t, n in sorted(rels.items()):
            rel_rows.append((label, t, n))

    def write(name, rows):
        if not rows:
            return
        with open(os.path.join(a.out, name), 'w', newline='', encoding='utf-8') as fh:
            w = csv.DictWriter(fh, list(rows[0]), delimiter='\t'); w.writeheader(); w.writerows(rows)
    write('scores.tsv', score_rows); write('cost.tsv', cost_rows)
    with open(os.path.join(a.out, 'per_record.tsv'), 'w', encoding='utf-8') as fh:
        fh.write('run\trecord\tkind\tn_model\tgold_any\tgold_maj\thit_maj\tok_any\n')
        fh.writelines('\t'.join(map(str, r)) + '\n' for r in rec_rows)
    with open(os.path.join(a.out, 'relations.tsv'), 'w', encoding='utf-8') as fh:
        fh.write('run\ttype\tn\n'); fh.writelines('\t'.join(map(str, r)) + '\n' for r in rel_rows)
    with open(os.path.join(a.out, 'review_local.tsv'), 'w', encoding='utf-8') as fh:
        fh.write('run\trecord\tkind\twhat\tannotators\tquote\toverlapping_kinds_on_the_other_side\tstart\tend\n')   # start, end: in the normalized text
        fh.writelines('\t'.join(str(x).replace('\t', ' ').replace('\n', ' ') for x in r) + '\n' for r in review)
    np_ = sum(1 for units, _ in gold.values() for u in units if u['kind'] == 'person')
    print(f'records {len(inputs)}; gold person units {np_}; runs {", ".join(runs)}; tables in {a.out}')
    for r in score_rows:
        if r['kind'] in ('person', 'ALL'):
            print(f"{r['run']:8} {r['kind']:7} model {r['n_model']:4}  R_maj {r['R_maj']:>5}  R_any {r['R_any']:>5}  P_any {r['P_any']:>5}  P_maj {r['P_maj']:>5}")
    for r in cost_rows:
        print(f"{r['run']:8} {r['model']}: ${r['usd']} for {r['chars']} chars, {r['seconds']}s; failed {r['failed']}, repaired {r['repaired']}, problems left {r['problems_left']}")


if __name__ == '__main__':
    main()
