"""Offline, cross-fitted mismatch diagnostics. Numeric observations only, no released model."""
import json,random,re,sys,hashlib,os
from collections import Counter
from pathlib import Path
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import ExtraTreesClassifier
from lexical15 import features

PILOT='e95749454a64ffb08cf120991ca6265c1d31121e6515486d4ab97ef0066fdf15'

def signals(q,a,model):
    if model=='linear':
        result=[]
        for width in (1,2,3):
            x,y=features(q,width),features(a,width)
            same=sum((x&y).values())
            result.extend([same/max(sum(x.values()),1),same/max(sum(y.values()),1)])
        return result
    q,a=[re.sub(r'\s','',x.lower())[:1500] for x in (q,a)]
    vals=[]
    for pat in [r'\d+',r'[a-z]{2,}',r'[\u4e00-\u9fff]',r'[，。？、！：]']:
        x,y=[set(re.findall(pat,t)) for t in (q,a)]
        vals.append(len(x&y)/max(1,len(x|y)))
    for k in (2,4,6):
        vals.append(sum(q[j:j+k] in a for j in range(0,len(q)-k+1,k))/max(1,len(q)//k))
    vals.extend([len(a)/max(1,len(q)),len(a),len(q)])
    return vals

def pairs(group,seed):
    out=[]
    rng=random.Random(seed)
    for name in ('aya','belle','coig'):
        data=[r for r in group if r['source']==name]
        rng.shuffle(data)
        for i,r in enumerate(data):
            for match,answer in [(1,r['answer']),(0,data[(i+1)%len(data)]['answer'])]:
                out.append((r['key'],r['prompt'],answer,match))
    return out

def run(pilot,out):
    if hashlib.sha256(pilot.read_bytes()).hexdigest()!=PILOT:raise ValueError('version')
    rows=[json.loads(l) for l in pilot.read_text().splitlines()]
    selected=[r for r in rows if r['source'] in ('aya','belle','coig')]
    folds=[[] for _ in range(5)]
    for name in ('aya','belle','coig'):
        subset=[r for r in selected if r['source']==name]
        random.Random(1616).shuffle(subset)
        for i,row in enumerate(subset):folds[i%5].append(row)
    predictions={}
    for i,test in enumerate(folds):
        for model,clf,offset in [('linear',LogisticRegression(C=4,max_iter=500),1),('trees',ExtraTreesClassifier(n_estimators=100,min_samples_leaf=2,random_state=i,n_jobs=1),3)]:
            train=folds[(i+offset)%5]+folds[(i+offset+1)%5]
            for field in ('answer','prompt'):
                assert not {r[field] for r in train}&{r[field] for r in test}
            data=pairs(train,1616+i)
            clf.fit([signals(q,a,model) for _,q,a,_ in data],[v for *_,v in data])
            for k,q,a,v in pairs(test,1620+i):
                predictions.setdefault((k,v),{})[model]=int(clf.predict([signals(q,a,model)])[0])
    report={}
    for flag,group in [(1,'original'),(0,'shuffled')]:
        values=[v for (_,f),v in predictions.items() if f==flag]
        report[group]=dict(total=len(values),both_flag=sum(not any(v.values()) for v in values),
             disagree=sum(len(set(v.values()))>1 for v in values),both_keep=sum(all(v.values()) for v in values))
    with out.open('x') as fp:
        json.dump({k:v for (k,label),v in predictions.items() if label},fp)
    print(json.dumps(report,indent=2))
if __name__=='__main__':
    os.umask(0o077)
    run(*map(Path,sys.argv[1:]))
