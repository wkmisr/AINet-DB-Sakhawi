import sys,json,time
sys.path.insert(0,'/home/claude/ainet-db-sakhawi/tools/identify'); import aind_names as A
sys.path.insert(0,'/home/claude/ainet-db-sakhawi/tools/identify/trial'); import make_input
ix=A.Index(); P=json.load(open('/tmp/cost/pairs.json'))
ntext={}
out=[]; t0=time.time()
for n,x in enumerate(P):
    if not x['words'] or x['rec'] not in ix.pos: continue
    if x['rec'] not in ntext: ntext[x['rec']]=' '+' '.join(A.tokens(ix.read(x['rec'])))+' '
    verb=(' '+' '.join(A.tokens(x['words']))+' ') in ntext[x['rec']]
    kind=make_input.kin_of(x.get('subtype')) if x['src']=='relation' else None
    try: res,_=ix.presearch(x['rec'],x['words'],kind=kind,k=20)
    except Exception as e: res=[]
    out.append(dict(x,verbatim=verb,cands=[(p,s,w) for p,s,w in res if s>0]))
    if n%500==0: print(n,round(time.time()-t0),flush=True)
json.dump(out,open('/tmp/cost/pre.json','w'),ensure_ascii=False); print('done',len(out))
