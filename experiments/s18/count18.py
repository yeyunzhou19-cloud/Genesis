"""Matched window count model. Restrict dictionary to contexts queried at evaluation."""
from study18 import *
from collections import defaultdict
def contexts(s,i):
    for n in range(1,min(5,i)+1):
        key=tuple(s[i-n:i])
        if 0 in key:
            break
        yield key

def predict(table,samples):
    base=torch.full((V,),.1,dtype=torch.float64)
    for c,freq in table[()].items():
        base[c]+=freq
    base/=base.sum()
    groups={}
    scores=[]
    for seq in samples:
        for i,token in enumerate(seq[1:],1):
            if not token:
                continue
            keys=tuple(contexts(seq,i))
            if keys not in groups:
                p=base.clone()
                for k in keys:
                    hist=table.get(k)
                    if not hist:
                        continue
                    w=2*len(hist)
                    p.mul_(w)
                    p[list(hist)]+=torch.tensor(list(hist.values()),dtype=p.dtype)
                    p.div_(w+sum(hist.values()))
                groups[keys]=p
            p=groups[keys]
            hit=int(p.argmax())==token
            han='\u4e00'<=vocab[token]<='\u9fff'
            scores.append((hit,han,hit and han,int(p.argmax())==ids['，'],-float(p[token].log2()),token==ids['，']))
    n=len(scores)
    a,b,c,d,e,f=map(sum,zip(*scores))
    return dict(known=n,correct=a,han=b,han_correct=c,comma=d,bpc=round(e/n,6),comma_baseline=round(f*100/n,5))

def run():
    samples={k:fragments(k,128).tolist() for k in TEST}
    wanted={key for seqs in samples.values() for seq in seqs for i in range(1,len(seq)) for key in contexts(seq,i)}
    data,starts=windows()
    g=torch.Generator().manual_seed(42042)
    h=hashlib.sha256()
    table=defaultdict(Counter)
    rows=[]
    for i in range(1,STEPS+1):
        ix=starts[torch.randint(len(starts),(B,),generator=g)]
        h.update(ix.numpy().tobytes())
        for seq in data[ix].tolist():
            table[()].update(seq[1:])
            for j,c in enumerate(seq[1:],1):
                for key in contexts(seq,j):
                    if key in wanted:
                        table[key][c]+=1
        if i in (128,512,1024,2500,5000):
            assert sum(table[()].values())==i*B*L
            for k,seqs in samples.items():
                result=predict(table,seqs)
                print(i,k,result,flush=True)
                rows.append(dict(step=i,book=k,digest=h.hexdigest(),**result))
    with (ROOT/'counts.csv').open('w',newline='') as f:
        out=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        out.writeheader()
        out.writerows(rows)
if __name__=='__main__':
    run()
