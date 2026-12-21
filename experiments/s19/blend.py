"""Exploratory, fixed 50/50 probability mixture. No fitted weights."""
from baseline import *
from evaluate import load
def build():
    wanted={key for doc in DOCS for a in test(doc).tolist() for j in range(1,len(a)) for key in contexts(a,j)}
    table=defaultdict(Counter)
    for b in data().split(B):
        for a in b.tolist():
            for j,c in enumerate(a[1:],1):
                if c<0:
                    break
                table[()][c]+=1
                for key in contexts(a,j):
                    if key in wanted:
                        table[key][c]+=1
    assert sum(table[()].values())==6439616
    return table
def distribution(table,batch):
    prior=torch.full((s.V,),.1,dtype=torch.float64)
    for c,n in table[()].items():
        prior[c]+=n
    prior/=prior.sum()
    p=prior.repeat(len(batch),L,1)
    for i,a in enumerate(batch.tolist()):
        for j in range(1,len(a)):
            v=p[i,j-1]
            for key in contexts(a,j):
                hist=table.get(key)
                if hist:
                    w=2*len(hist)
                    v.mul_(w)
                    v[list(hist)]+=torch.tensor(list(hist.values()),dtype=v.dtype)
                    v.div_(w+sum(hist.values()))
    torch.testing.assert_close(p.sum(-1),torch.ones_like(p[:,:,0]))
    return p
@torch.inference_mode()
def measure(table):
    rows=[]
    for doc in DOCS:
        b=test(doc)
        x,y=parts(b)
        known=y!=0
        han=torch.tensor([len(c)==1 and '\u4e00'<=c<='\u9fff' for c in vocab])[y]
        rare=han&(y>500)
        stat=distribution(table,b)
        def collect(k,p):
            hit=p.argmax(-1)==y
            bits=-p.gather(2,y.unsqueeze(-1)).squeeze(-1).log2()
            vals=dict(known=known,correct=known&hit,han=han,han_hit=han&hit,rare=rare,
                      rare_hit=rare&hit,bits=bits*known)
            counts={n:v.reshape(128,64).sum(1).tolist() for n,v in vals.items()}
            for j in range(128):
                rows.append(dict(kind=k,doc=doc,fragment=j,**{n:v[j] for n,v in counts.items()}))
        collect('counts',stat)
        ref=next(r for r in read('counts.csv') if int(r['step'])==STEPS[-1] and int(r['doc'])==doc)
        sub=rows[-128:]
        assert sum(r['han_hit'] for r in sub)==int(ref['han_correct'])
        assert sum(r['correct'] for r in sub)==int(ref['correct'])
        assert abs(sum(r['bits'] for r in sub)/int(ref['known'])-float(ref['bpc']))<1e-6
        for k in ['ctm','gru']:
            net=load(k,STEPS[-1])
            p=torch.cat([net(z).softmax(-1) for z in x.split(32)])
            collect(k+'+counts',(p+stat)*.5)
    return rows
def report(rows):
    summary=[]
    for k in ('counts','ctm+counts','gru+counts'):
        for doc in (*DOCS,0):
            ss=[r for r in rows if r['kind']==k and (r['doc']==doc if doc else r['doc'] in TEST)]
            assert len(ss)==(128 if doc else 256)
            def total(key):
                return sum(r[key] for r in ss)
            summary.append(dict(kind=k,doc=doc,accuracy=round(100*total('correct')/total('known'),4),
                                han=round(100*total('han_hit')/total('han'),4),
                                rare=round(100*total('rare_hit')/total('rare'),4),
                                bpc=round(total('bits')/total('known'),5)))
    write('blend.csv',summary)
if __name__=='__main__':
    table=build()
    print('prefixes',len(table)-1,'entries',sum(len(v) for v in table.values()),flush=True)
    rows=measure(table)
    write('blend_fragments.csv',rows)
    report(rows)
