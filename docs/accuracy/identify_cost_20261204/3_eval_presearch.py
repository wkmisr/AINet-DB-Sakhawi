import json,collections,random
P=json.load(open('/tmp/cost/pre.json'))
print('pairs with words',len(P),'verbatim in text',sum(x['verbatim'] for x in P))
V=[x for x in P if x['verbatim']]
cls=lambda t:'entry' if t.startswith('AIND') else 'needid' if t=='NEEDID' else 'registry'
print('truth classes',collections.Counter(cls(x['target']) for x in V))
E=[x for x in V if cls(x['target'])=='entry']
def rank(x):
    for i,c in enumerate(x['cands']):
        if c[0]==x['target']: return i+1
    return 0
r=[rank(x) for x in E]
n=len(E)
print('entry truths',n,'| recall@1 %.3f @3 %.3f @5 %.3f @10 %.3f @20 %.3f'%tuple(sum(1 for q in r if 0<q<=k)/n for k in (1,3,5,10,20)))
# frequent targets
c=collections.Counter(x['target'] for x in V if x['target']!='NEEDID')
tot=sum(c.values()); acc=0
for k in (1,2,5,10,20,50,100):
    print('top',k,'targets cover %.3f'%(sum(v for _,v in c.most_common(k))/tot), end=' | ')
print(); print(c.most_common(8))
# script-only acceptance: top-1 with score >= S and margin >= M
def top(x):
    cs=x['cands']
    if not cs: return None,0,0
    return cs[0][0],cs[0][1],cs[0][1]-(cs[1][1] if len(cs)>1 else 0)
print('\naccept top-1 when score>=S and margin>=M  (over ALL verbatim mentions, n=%d)'%len(V))
print('S   M   accepted  share  correct  WRONG(entry≠)  WRONG(no entry)  precision')
for S in (15,20,25,30,40):
    for M in (5,10,15,20):
        a=[(x,top(x)) for x in V]; a=[(x,t) for x,t in a if t[0] and t[1]>=S and t[2]>=M]
        ok=sum(1 for x,t in a if t[0]==x['target']); w1=sum(1 for x,t in a if t[0]!=x['target'] and cls(x['target'])=='entry'); w2=len(a)-ok-w1
        print(S,M,len(a),'%.3f'%(len(a)/len(V)),ok,w1,w2,'%.4f'%(ok/len(a) if a else 0))
json.dump([x for x in V],open('/tmp/cost/V.json','w'),ensure_ascii=False)
