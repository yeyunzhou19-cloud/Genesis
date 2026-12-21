from depth import *
from memory16 import cache,contexts
from collections import defaultdict
MODES=('clean','noisy','wait','repair')

def load(name):
    file=name+'.pt'
    hashes={p:h for h,p in [line.split() for line in (ROOT/'weights.sha256').read_text().splitlines()]}
    data=b''.join(f.read_bytes() for f in sorted((ROOT/'runs').glob(file+'.?')))
    assert hashlib.sha256(data).hexdigest()==hashes[file]
    model=Model(name.split('-')[0])
    model.load_state_dict(torch.load(io.BytesIO(data),weights_only=True))
    return model.eval()

def count_baseline():
    # Count only requested prefixes. No held-out continuations enter training counts.
    wanted=set()
    for doc in TEST.values():
        seq=encode(doc).tolist()
        for i in range(1,len(seq)):
            wanted.update(contexts(seq,i))
            wanted.add((seq[i-1],))
    table=defaultdict(Counter)
    seq=encode(TRAIN).tolist()
    table[()]=Counter(seq)
    for i in range(1,len(seq)):
        for n in range(1,min(i,5)+1):
            k=tuple(seq[i-n:i])
            if k in wanted and 0 not in k:
                table[k][seq[i]]+=1
    return table

def count_prob(seq,table):
    base=torch.full((V,),.1)
    for c,v in table[()].items():
        base[c]+=v
    p=(base/base.sum()).repeat(len(seq)-1,1)
    for i in range(1,len(seq)):
        for n in range(1,min(i,5)+1):
            hist=table.get(tuple(seq[i-n:i]))
            if hist:
                w=2*len(hist)
                q=p[i-1]
                q.mul_(w)
                q[list(hist)]+=torch.tensor(list(hist.values()),dtype=q.dtype)
                q.div_(w+sum(hist.values()))
    return p

def save(file,rows):
    with (ROOT/file).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def summary(rows):
    result=[]
    for k,t,step,mode,doc in dict.fromkeys((r['kind'],r['ticks'],r['step'],r['mode'],r['doc']) for r in rows):
        group=[r for r in rows if (r['kind'],r['ticks'],r['step'],r['mode'],r['doc'])==(k,t,step,mode,doc)]
        total=lambda key:sum(r[key] for r in group)
        result.append(dict(kind=k,ticks=t,step=step,mode=mode,doc=doc,
                           bpc=round(total('bits')/total('n'),5),
                           accuracy=round(100*total('correct')/total('n'),4),
                           han_accuracy=round(100*total('han_correct')/total('han_n'),4)))
    return result

def record(p,doc,seq,memories,k,t,s,step):
    y=seq[1:]
    known=y!=0
    han=torch.tensor(['\u4e00'<=x<='\u9fff' for x in TEST[doc][1:]]) & known
    rows=[]
    for mode in ('off',*MODES):
        if mode=='off':
            q=p
            hit=torch.zeros_like(known)
        else:
            mem=memories[mode]
            hit=mem.sum(1)>0
            q=torch.where(hit[:,None],.65*p+.35*mem,p)
        assert torch.allclose(q.sum(1),torch.ones_like(y,dtype=torch.float),atol=2e-5)
        correct=q.argmax(1)==y
        prob=q[known].gather(1,y[known,None]).flatten().double()
        assert (prob>0).all()
        rows.append(dict(kind=k,ticks=t,seed=s,step=step,mode=mode,doc=doc,n=int(known.sum()),
            hits=int((known&hit).sum()),correct=int((known&correct).sum()),bits=float(-prob.log2().sum()),
            han_n=int(han.sum()),han_correct=int((han&correct).sum())))
    return rows

def assemble():
    allmem={}
    for doc,text in TEST.items():
        seq=encode(text)
        mask=(torch.rand(len(seq),generator=torch.Generator().manual_seed(216))<.2).tolist()
        memories={}
        for mode in MODES:
            memories[mode],n=cache(seq.tolist(),mode,mask)
            print(doc,mode,'retracted',n,flush=True)
        allmem[doc]=(seq,memories)
    return allmem

@torch.inference_mode()
def score(job):
    k,t,s=job
    table=count_baseline() if k=='counts' else None
    rows=[]
    for step in sorted({STEPS//t,STEPS} if table is None else {0}):
        if table is None:
            model=load(tag(k,t,s,step))
        for doc,(seq,memories) in ALLMEM.items():
            if table is not None:
                p=count_prob(seq.tolist(),table)
            else:
                p=torch.cat([model(x,t).flatten(0,1).softmax(-1) for x in seq[:-1].view(-1,L).split(32)])
            rows+=record(p,doc,seq,memories,k,t,s,step)
    print(job,'scored',flush=True)
    return rows

if __name__=='__main__':
    ALLMEM=assemble()
    with get_context('fork').Pool(3) as pool:
        rows=sum(pool.map(score,JOBS+[('counts',1,0)],chunksize=1),[])
    save('scores.csv',rows)
    save('summary.csv',summary(rows))
