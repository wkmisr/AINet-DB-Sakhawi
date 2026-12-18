import json,collections,sys,random
sys.path.insert(0,'/home/claude/ainet-db-sakhawi/tools/identify'); import aind_names as A
sys.path.insert(0,'/home/claude/ainet-db-sakhawi/tools/identify/trial'); import make_input
ix=A.Index()
V=json.load(open('/tmp/cost/V.json'))
for x in V: x['form']=' '.join(A.tokens(x['words']))
KIN={'father','son','brother','grandfather','grandson','paternal_uncle','daughter','sister','mother','cousin','siblings_child'}
sub=collections.Counter(x.get('subtype') for x in V if x['src']=='relation'); print(sub.most_common(14))
K=[x for x in V if x['src']=='relation' and make_input.kin_of(x.get('subtype'))]
print('kin mentions',len(K),collections.Counter('entry' if x['target'].startswith('AIND') else x['target'][:5] for x in K))
# genealogy candidates only
def gen_c(x): return [c for c in x['cands'] if any(w.startswith('genealogy') for w in c[2])]
def name_c(x): return [c for c in x['cands'] if any(not w.startswith(('genealogy','neighbour')) for w in c[2])]
rows=collections.Counter(); wrong=[]
for x in K:
    g=gen_c(x); both=[c for c in g if any(not w.startswith(('genealogy','neighbour')) for w in c[2])]
    key='gen∩name==1' if len(both)==1 else 'gen∩name>1' if len(both)>1 else 'gen only' if g else 'none'
    if key=='gen∩name==1':
        ok=both[0][0]==x['target']; rows[key+(' ok' if ok else ' WRONG')]+=1
        if not ok: wrong.append((x['rec'],x['subtype'],x['words'],both[0][0],x['target']))
    else: rows[key]+=1
print(rows); [print('  ',w) for w in wrong[:15]]
# neighbour pointers
N=[x for x in V if any(w.startswith('neighbour') for c in x['cands'] for w in c[2])]
ok=sum(1 for x in N if x['cands'][0][0]==x['target']); print('pointer mentions',len(N),'top1 ok',ok)
# combined script tier: dictionary(minN3, >=2 tokens or in frequent list) + genealogy∩name==1 + pointer
recs=sorted({x['rec'] for x in V}); random.seed(65); random.shuffle(recs); fold={r:i%5 for i,r in enumerate(recs)}
acc=ok=0; how=collections.Counter(); W=[]
for f in range(5):
    tr=collections.defaultdict(collections.Counter)
    for x in V:
        if fold[x['rec']]!=f: tr[x['form']][x['target']]+=1
    for x in V:
        if fold[x['rec']]!=f: continue
        pred=None; c=tr.get(x['form'])
        if c:
            t,n=c.most_common(1)[0]; tot=sum(c.values())
            if t!='NEEDID' and tot>=5 and n==tot and (len(x['form'].split())>=2 or tot>=20): pred=(t,'dict')
        if not pred and x['src']=='relation' and make_input.kin_of(x.get('subtype')):
            both=[c for c in gen_c(x) if any(not w.startswith(('genealogy','neighbour')) for w in c[2])]
            if len(both)==1: pred=(both[0][0],'kin')
        if not pred and x['cands'] and any(w.startswith('neighbour') for w in x['cands'][0][2]): pred=(x['cands'][0][0],'pointer')
        if pred:
            acc+=1; how[pred[1]]+=1
            if pred[0]==x['target']: ok+=1
            else: W.append((pred[1],x['rec'],x['words'],pred[0],x['target']))
print('combined: accepted',acc,'share %.3f'%(acc/len(V)),'correct',ok,'wrong',len(W),'precision %.4f'%(ok/acc),how)
[print('  ',w) for w in W[:20]]
