"""Choose the lives of the next try: by length, at random with a fixed seed. Index lines, transfers, lives already seen are out."""
import re, glob, os, random, collections
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
C=open(ROOT + '/0__DawForAIND_renumbered_B54_split20260905.txt',encoding='utf-8').read()
done={re.search(r'(AIND-D\d+[a-z]?)_',f).group(1) for f in glob.glob(ROOT + '/Individuals/*/*.xml')}|{f for f in [l.strip() for l in open(ROOT + '/tools/pipeline/lists/first100_B174.txt') if l.startswith('AIND')]}
seen={'AIND-D05781','AIND-D10588','AIND-D13736','AIND-D01906','AIND-D02041','AIND-D09429','AIND-D13694','AIND-D00974','AIND-D06861','AIND-D09431'}
for g in (ROOT + '/tools/extract',ROOT + '/tools/identify',ROOT + '/tools/pipeline',ROOT + '/docs/guidelines'):
    for f in glob.glob(g+'/**/*',recursive=True):
        if f.endswith(('.md','.json','.py')) and '/lists/' not in f: seen|=set(re.findall(r'AIND-D\d{5}[a-z]?',open(f,encoding='utf-8').read()))
E=[(m.group(1),int(m.group(2)),re.sub(r'\s+',' ',m.group(3)).strip()) for m in re.finditer(r'###\$(AIND-D(\d+)[a-z]?) \| \d+\$#(.*?)(?=^###|\Z)',C,re.S|re.M)]
last=max(n for i,n,t in E if n<11400 and re.match(r'\$ \d+ أبو',t))
index=lambda n: last<n<12844
c=collections.Counter(); P=[]
for i,n,t in E:
    if i in done: continue
    k='transfer' if t.startswith('$$$') else 'index' if index(n) else 'life'
    c[k]+=1
    if k=='life': P.append((i,len(t)))
tot=sum(l for _,l in P); print('index from D%d'%(last+1),dict(c),'mean',round(tot/len(P)))
B=[(0,400,10),(400,1500,10),(1500,3000,5),(3000,10**6,0)]
rng=random.Random(20261227); out=[]
for a,b,k in B:
    x=sorted(p for p in P if a<=p[1]<b); y=[p for p in x if p[0] not in seen]
    s=rng.sample(y,k); out+=s
    print(a,b,len(x),f'{sum(l for _,l in x)/tot:.0%} of text','| chosen',k,'chars',sum(l for _,l in s))
print('total',sum(l for _,l in out)); print(sorted(out))
