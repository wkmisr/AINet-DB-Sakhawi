import re,glob,os,json,sys
TRIAL={'AIND-D05781','AIND-D10588','AIND-D13736','AIND-D01906','AIND-D02041','AIND-D09429','AIND-D13694','AIND-D00974','AIND-D06861','AIND-D09431'}
out=[]
REL=re.compile(r'<relation\b([^>]*)>(.*?)</relation>',re.S)
EV=re.compile(r'<event\b([^>]*)>(.*?)</event>',re.S)
PN=re.compile(r'<persName\b([^>]*)>(.*?)</persName>',re.S)
at=lambda s,k:(re.search(r'\b%s="([^"]*)"'%k,s) or [None,''])[1]
strip=lambda s:re.sub(r'\s+',' ',re.sub(r'<[^>]+>','',s)).strip()
for f in glob.glob('Individuals/*/*.xml'):
    rid=os.path.basename(f).split('_')[0]
    if rid in TRIAL: continue
    s=open(f,encoding='utf-8').read()
    body=s.split('<respStmt')[0]
    for a,inner in REL.findall(body):
        act=[x.lstrip('#') for x in at(a,'active').split()]; pas=[x.lstrip('#') for x in at(a,'passive').split()]
        mut=[x.lstrip('#') for x in at(a,'mutual').split()]
        others=[x for x in act+pas+mut if x!=rid]
        m=re.search(r'<desc xml:lang="ar">(.*?)</desc>',inner,re.S)
        words=strip(m[1]) if m else ''
        role='active' if rid in pas else 'passive' if rid in act else 'mutual'
        for o in others:
            out.append({'rec':rid,'src':'relation','subtype':at(a,'subtype'),'type':at(a,'type'),'words':words,'target':o,'other_is':role,'n_others':len(others)})
    for a,inner in EV.findall(body):
        for pa,pw in PN.findall(inner):
            t=at(pa,'ref').lstrip('#')
            if t and t!=rid: out.append({'rec':rid,'src':'event','subtype':at(a,'subtype'),'type':at(a,'type'),'words':strip(pw),'target':t})
json.dump(out,open('/tmp/cost/pairs.json','w'),ensure_ascii=False)
import collections
print(len(out),collections.Counter(x['src'] for x in out))
print(collections.Counter(x['target'].split('-')[0][:6] if not x['target'].startswith('wd') else 'wd' for x in out).most_common(8))
print('empty words',sum(1 for x in out if not x['words']), 'records',len({x['rec'] for x in out}))
for x in out[:6]+out[5000:5006]: print(x)
