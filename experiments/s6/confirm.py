"""Remaining 60 held-out orders, never used for the primary report."""
from evaluate import problems,write
from experiment import *
@torch.no_grad()
def check(job):
    tag,seed=job
    m=load_model('joint8',seed,f'{tag}-{seed}').eval()
    seen=problems()[0][:,:4,:6].argmax(2).unique(dim=0)
    perm=orders(4,True)
    fresh=perm[~(perm[:,None]==seen).all(-1).any(1)]
    assert len(fresh)==60
    keys=fresh.repeat_interleave(64,0)
    values=torch.tensor(list(itertools.product([0,1],repeat=4))).repeat(60,1).repeat_interleave(4,0)
    q=torch.arange(4).repeat(960)
    rows=[]
    for n in (1,8):
        x,y=make(keys,values,q,torch.full_like(q,-1),noise=n)
        if n==1:
            x[:,-2]=0
        logits=torch.cat([m(b) for b in x.split(256)])
        assert torch.isfinite(logits).all()
        hits=(logits.argmax(1)==y).view(-1,4)
        rows.append(dict(group=tag,seed=seed,condition='clean' if n==1 else 'repeat',
                         correct=int(hits.sum()),exact=int(hits.all(1).sum())))
    return rows
if __name__=='__main__':
    with mp.get_context('fork').Pool(6) as pool:
        rows=sum(pool.map(check,[(k,s) for k in ['joint8','iid','repeated'] for s in SEEDS],chunksize=1),[])
    write('confirmation.csv',rows)
