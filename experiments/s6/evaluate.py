"""Evaluation never uses training orders or selects checkpoints by test accuracy."""
from continual import *
from functools import lru_cache

@lru_cache(None)
def problems(n=4,scenario='clean',task=0):
    # Balanced under cyclic relabelling. Enumerate all binary contents for each order.
    base=orders(n,True)
    base=base[base[:,0]==0]
    gen=torch.Generator().manual_seed(1600+n)
    base=base[torch.randperm(len(base),generator=gen)[:2]]
    perm=torch.cat([(base+i)%6 for i in range(6)])
    assert (perm[:,1]-perm[:,0]).remainder(6).eq(1).all()
    assert not torch.isin(perm[:,0]*6+perm[:,1],TRAIN[:,0]*6+TRAIN[:,1]).any()
    vals=torch.tensor(list(itertools.product([0,1],repeat=n)))
    keys=perm.repeat_interleave(len(vals)*n,0)
    values=vals.repeat_interleave(n,0).repeat(len(perm),1)
    query=torch.arange(n).repeat(len(keys)//n)
    flip=torch.full_like(query,-1)
    if scenario.startswith('update'):
        flip.fill_(int(scenario[-1]))
    count=8 if scenario=='repeat' else 1
    x,y=make(keys,values,query,flip,count,task)
    if scenario in ('clean','capacity') or scenario.startswith('update'):
        x[:,n+1:-1]=0
    elif scenario=='same':
        x[:,-2,6]*=-1
    elif scenario not in ('opposite','repeat'):
        raise ValueError(scenario)
    # Independent last-trusted-write oracle.
    hit=(x[:,:-1,:6]*x[:,None,-1,:6]).sum(-1).bool() & (x[:,:-1,7]>0)
    last=(hit.long()*torch.arange(1,x.shape[1])).amax(1)-1
    assert (last>=0).all()
    assert torch.equal((x[torch.arange(len(x)),last,6]>0).long()^task,y)
    return x,y

def measure(m,n,scenario,task=0,ablate=None):
    x,y=problems(n,scenario,task)
    logits=torch.cat([m(chunk,ablate) for chunk in x.split(256)])
    assert torch.isfinite(logits).all()
    pred=logits.argmax(1).view(-1,n)
    target=y.view(-1,n)
    h=pred==target
    valid=(target.sum(1)>0)&(target.sum(1)<n)
    changed=pred!=pred[:,:1]
    scores=dict(nq=len(x),correct=int(h.sum()),groups=len(h),exact=int(h.all(1).sum()),
               varied=int(valid.sum()),constant=int((valid&~changed.any(1)).sum()),updated='',retained='')
    if scenario.startswith('update'):
        scores['updated']=int(h[:,int(scenario[-1])].sum())
        scores['retained']=int(h.sum())-scores['updated']
    return scores

@torch.no_grad()
def evaluate(job):
    arm,s=job
    follow=arm in POLICIES
    m=load_model('joint8' if follow else arm,s,f'{arm}-{s}').eval()
    tests=[(4,'clean',0,None)]
    if follow or arm=='joint8':
        tests.append((4,'clean',1,None))
    if not follow:
        tests.extend((4,k,0,None) for k in ('same','opposite','repeat','update0','update1','update2','update3'))
        tests.extend((n,'capacity',0,None) for n in (5,6))
        if arm.startswith('joint'):
            tests.extend((4,'clean',0,k) for k in ('core','slots'))
    rows=[]
    for n,scenario,task,ablate in tests:
        r=measure(m,n,scenario,task,ablate)
        rows.append(dict(arm=arm,seed=s,keys=n,scenario=scenario,task=task,removed=ablate or '-',**r))
    print(arm,s,flush=True)
    return rows

def write(path,rows):
    with open(path,'w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

if __name__=='__main__':
    jobs=[(k,s) for k in ARMS+POLICIES for s in SEEDS]
    with mp.get_context('fork').Pool(6) as pool:
        rows=sum(pool.map(evaluate,jobs,chunksize=1),[])
    write('scores.csv',rows)
