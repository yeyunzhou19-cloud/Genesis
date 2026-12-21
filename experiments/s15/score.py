"""Score causally, including a smoothed count baseline and an online suffix cache."""
from collections import defaultdict,Counter
from language import *
import io

def load(kind,s):
    model=LM(kind)
    name=f"{kind}-{s}.pt"
    data=b"".join((ROOT/"runs"/f"{name}.{i}").read_bytes() for i in range(4))
    checks={name:h for h,name in (line.split() for line in (ROOT/"weights.sha256").read_text().splitlines())}
    assert hashlib.sha256(data).hexdigest()==checks[name]
    model.load_state_dict(torch.load(io.BytesIO(data),weights_only=True))
    return model.eval()

def keys(seq,i,lo=2):
    # i is the position to predict. A key may use only observed, known characters.
    for n in range(min(i,5),lo-1,-1):
        k=tuple(seq[i-n:i])
        if 0 not in k:
            yield k

def count_model():
    counts=defaultdict(Counter)
    for d in TRAIN:
        seq=encode(DOCS[d]).tolist()
        for i,ch in enumerate(seq):
            for k in keys(seq,i,0):
                counts[k][ch]+=1
    return counts

def count_prob(seq,counts):
    # Back off to smoothed unigram, then interpolate in order of increasing length.
    base=torch.full((V,),.1)
    for c,n in counts[()].items():
        base[c]+=n
    base/=base.sum()
    probs=base.repeat(len(seq)-1,1)
    for i in range(1,len(seq)):
        p=probs[i-1]
        for k in reversed(list(keys(seq,i,1))):
            if k not in counts:
                continue
            seen=counts[k]
            weight=2*len(seen)
            p.mul_(weight)
            for c,n in seen.items():
                p[c]+=n
            p.div_(weight+sum(seen.values()))
    return probs

def memory(seq):
    counts=defaultdict(Counter)
    out=torch.zeros(len(seq)-1,V)
    for i in range(1,len(seq)):
        context=list(keys(seq,i))
        for k in context:
            if k in counts:
                history=counts[k]
                for c,n in history.items():
                    out[i-1,c]=n/sum(history.values())
                break
        # Teacher forcing: only after predicting i may we write its true value.
        if seq[i]:
            for k in context:
                counts[k][seq[i]]+=1
    return out

def measure(name,seed,ticks,doc,seq,probs,cache):
    target=torch.tensor(seq[1:])
    known=target!=0
    hit=cache.sum(1)>0
    assert torch.isfinite(probs).all()
    assert torch.allclose(probs.sum(1),torch.ones(len(target)),atol=1e-5)
    rows=[]
    for mode in ('off','history','wrong'):
        p=probs
        if mode!='off':
            mem=cache if mode=='history' else torch.cat([cache[:,:1],cache[:,1:].roll(1,1)],1)
            p=torch.where(hit[:,None],.65*probs+.35*mem,probs)
        a=p[known].gather(1,target[known,None]).flatten().double()
        assert (a>0).all()
        rows.append(dict(model=name,seed=seed,ticks=ticks,doc=doc,memory=mode,
                         n=int(known.sum()),unknown=int((~known).sum()),hits=int((hit&known).sum()),
                         correct=int((p[known].argmax(1)==target[known]).sum()),
                         bits=float(-a.log2().sum())))
    return rows

def write(file,rows):
    with (ROOT/file).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def summary(rows):
    result=[]
    for name,ticks,mode in dict.fromkeys((r['model'],r['ticks'],r['memory']) for r in rows):
        group=[r for r in rows if (r['model'],r['ticks'],r['memory'])==(name,ticks,mode)]
        total=lambda k:sum(r[k] for r in group)
        result.append(dict(model=name,ticks=ticks,memory=mode,bpc=round(total('bits')/total('n'),5),
                           accuracy=round(100*total('correct')/total('n'),4)))
    return result

@torch.inference_mode()
def evaluate(job):
    kind,s=job
    model=load(kind,s) if kind!='counts' else None
    counts=count_model() if model is None else None
    rows=[]
    for doc in TEST:
        seq=encode(DOCS[doc])
        src=seq[:-1]
        chunks=F.pad(src,(0,(-len(src))%L)).view(-1,L)
        seq=seq.tolist()
        cache=memory(seq)
        for ticks in ((1,2,4) if kind in ('ctm','cmm') else (1,)):
            if model is None:
                probs=count_prob(seq,counts)
            else:
                logits=torch.cat([model(x,ticks) for x in chunks.split(32)])
                probs=logits.flatten(0,1)[:len(src)].softmax(-1)
            rows.extend(measure(kind,s,ticks,doc,seq,probs,cache))
    print(kind,s,'scored',flush=True)
    return rows

if __name__=='__main__':
    with get_context('fork').Pool(3) as pool:
        rows=sum(pool.map(evaluate,[(k,s) for s in SEEDS for k in ('cmm','ctm','transformer')]+[('counts',0)]),[])
    write('scores.csv',rows)
    write('summary.csv',summary(rows))
