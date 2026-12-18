import json,collections,random,sys
sys.path.insert(0,'/home/claude/ainet-db-sakhawi/tools/identify'); import aind_names as A
V=json.load(open('/tmp/cost/V.json'))
for x in V: x['form']=' '.join(A.tokens(x['words']))
recs=sorted({x['rec'] for x in V}); random.seed(65); random.shuffle(recs); fold={r:i%5 for i,r in enumerate(recs)}
print('mentions',len(V))
print('minN purity | accepted share | correct wrong precision')
for minn in (2,3,5,8):
  for pur in (1.0,0.95):
    acc=ok=0; wrong=[]
    for f in range(5):
        tr=collections.defaultdict(collections.Counter)
        for x in V:
            if fold[x['rec']]!=f: tr[x['form']][x['target']]+=1
        for x in V:
            if fold[x['rec']]!=f: continue
            c=tr.get(x['form'])
            if not c: continue
            t,n=c.most_common(1)[0]; tot=sum(c.values())
            if t=='NEEDID' or tot<minn or n/tot<pur: continue
            acc+=1
            if t==x['target']: ok+=1
            else: wrong.append((x['form'],t,x['target'],x['rec']))
    print(minn,pur,'|',acc,'%.3f'%(acc/len(V)),'|',ok,len(wrong),'%.4f'%(ok/acc))
    if minn==3 and pur==1.0: W=wrong
print('wrong at minN=3 purity=1:'); [print('  ',w) for w in W[:25]]
# what forms dominate
c=collections.Counter(x['form'] for x in V); print(c.most_common(25))
# one-token / kin-only forms share
kin={'ابوه','والده','ابيه','اخوه','اخيه','ولده','ابنه','جده','عمه','خاله','امه','والدته','زوجه','زوجته','اخته'}
print('kin-word-only mentions',sum(1 for x in V if set(x['form'].split())<=kin))
