"""The tools of tools.json, served from one in-memory index (design v5, sec. 4.2; guideline sec. 6.2)."""
import os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import aind_names as A

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = json.load(open(os.path.join(HERE, '..', 'prompts', 'tools.json'), encoding='utf-8'))['tools']
MAX_TEXT = 12000          # characters of one entry handed back by `read`


class Toolbox:
    def __init__(self, index=None):
        self.ix = index or A.Index()

    def head(self, pid):
        ix = self.ix
        d = {'id': pid, 'heading': ix.persons[ix.pos[pid]]['name']}
        r = ix.registry_row(pid) or {}
        if r.get('status') and r['status'] != 'active':
            d['status'] = r['status']
            if r.get('target'):
                d['target'] = r['target']
        return d

    def call(self, name, args):
        """Returns a JSON-serialisable result; errors come back as {'error': ...} so the model can react."""
        ix = self.ix
        try:
            k = int(args.get('k') or 20)
            if name == 'search_names':
                if args.get('record'):
                    res, _ = ix.presearch(args['record'], args['query'], kind=args.get('kin'), k=k)
                else:
                    res, _ = ix.search(args['query'], k=k)
                return [dict(self.head(p), score=s, why=w) for p, s, w in res]
            if name == 'genealogy':
                return [self.head(p) for p in ix.genealogy(args['record'], args['kin'])[:k]]
            if name == 'neighbours':
                return [self.head(p) for p in ix.neighbours(args['id'], int(args.get('n') or 2))]
            if name == 'read':
                pid = args['id']
                t = ix.read(pid)
                d = dict(self.head(pid), text=t[:MAX_TEXT])
                if len(t) > MAX_TEXT:
                    d['truncated'] = True
                return d
            if name == 'search_text':
                ex = {args['exclude']} if args.get('exclude') else None
                total, hits = ix.text_search(args['phrases'], k=k, exclude=ex)
                return {'total': total, 'hits': [dict(self.head(p), snippet=sn) for p, sn in hits]}
            if name == 'reverse':
                r = ix.reverse(args['id'])
                return {'xml_refs': r['xml'], 'text_hits': r['text'], 'text_patterns': r['text_patterns']}
            if name == 'authority':
                out = []
                for i, s, n, al, nt in ix.authority_search(args['query'], k=k, include_aind=bool(args.get('include_entries'))):
                    d = {'id': i, 'score': s, 'name': n, 'aliases': al, 'note': nt}
                    o = ix.out_of_scope_row(i)
                    if o:
                        d['out_of_scope_list'] = A.oos_label(o)
                    out.append(d)
                return out
            return {'error': f'unknown tool {name}'}
        except KeyError as e:
            return {'error': f'unknown ID or missing argument: {e}'}
        except Exception as e:                                  # a tool must never end the run
            return {'error': f'{type(e).__name__}: {e}'}
