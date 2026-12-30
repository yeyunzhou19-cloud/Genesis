"""Offline lexical diagnostics. No model inference, network or external packages."""
from collections import Counter
from pathlib import Path
import json,math,sys,os,re,hashlib

def features(text,width):
    terms=re.findall(r'[一-鿿]|[a-z0-9]+',text.casefold())
    return Counter(zip(*(terms[i:] for i in range(width))))

def rank(rows,width):
    result={}
    for source in ('aya','belle','coig'):
        group=[x for x in rows if x['source']==source]
        if len(group)!=50:raise ValueError('group')
        vectors=[features(r[field],width) for field in ('prompt','answer') for r in group]
        df=Counter(k for v in vectors for k in v)
        def scale(v):
            w={k:(1+math.log(n))*math.log(101/df[k]) for k,n in v.items()}
            length=math.sqrt(sum(t*t for t in w.values())) or 1
            return {k:t/length for k,t in w.items()}
        vec=list(map(scale,vectors))
        for i,row in enumerate(group):
            sim=[sum(v*a.get(k,0) for k,v in vec[i].items()) for a in vec[50:]]
            # Upper end of the tied rank, zero overlap is not a successful match.
            pos=sum(s>=sim[i] for s in sim)
            result[row['key']]=dict(rank=pos,total=50,weak=pos>25,zero=sim[i]==0,beats_shift=sim[i]>sim[(i+1)%50])
    return result

def run(pilot,out):
    lines=pilot.read_bytes()
    rows=[json.loads(s) for s in lines.splitlines()]
    results={'sha256':hashlib.sha256(lines).hexdigest(),'signals':{str(w):rank(rows,w) for w in (1,2)}}
    with out.open('x') as f:json.dump(results,f)

if __name__=='__main__':
    os.umask(0o077)
    run(*map(Path,sys.argv[1:]))
