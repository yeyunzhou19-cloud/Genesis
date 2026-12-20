"""Independent transfer check: is the value at one address different from the other?"""
from streams import *

@torch.inference_mode()
def test(s):
    g=torch.Generator().manual_seed(130701)
    n=8
    m,t=lookup(s),load(s)
    bank=t(BANK)
    ids=torch.cat([torch.rand((B,2048),generator=g).topk(n).indices for _ in range(T)]).reshape(T,B,n)
    k=pools[1][ids]
    vals=torch.randint(2,(T,B,n),generator=g)
    qa=torch.randint(n,(T,B),generator=g)
    qb=(qa+torch.randint(1,n,(T,B),generator=g))%n
    a=torch.arange(T)[:,None],torch.arange(B)[None,:],qa
    b=torch.arange(T)[:,None],torch.arange(B)[None,:],qb
    y=vals[a]!=vals[b]
    base=torch.tensor([.95,.55,.55])[torch.rand((B,3),generator=g).argsort(1)]
    rates=base.expand(T,-1,-1).clone()
    rates[8:24]=base.roll(1,1)
    rates[24:]=base.roll(2,1)
    past=torch.rand((B,3,H),generator=g)<(base**2+(1-base)**2)[:,:,None]
    obs=2*(vals[:,:,:,None]^(torch.rand((T,B,n,3),generator=g)>=rates[:,:,None,:]).long()).float()-1
    # A fixed differentiable XOR, not a learned rule. +1 represents differing bits.
    v=-retrieve(m,k,k[a],obs)*retrieve(m,k,k[b],obs)
    f=((obs[a]!=obs[b])==y[:,:,None]).float()
    assert torch.equal((-(obs[a]*obs[b])>0),obs[a]!=obs[b])
    rows=[]
    for lag in (1,5,99):
        h=histories(past.float(),f,lag)
        d=2**(torch.arange(8).float()/2)
        for method in ('vote','rolling','cmm','exp'):
            z=m.trust(((h*d).sum(-1,keepdim=True)/d.sum())).squeeze(-1) if method=='exp' else logits(method,m,bank,h)
            good=predict(v,z)==y
            rows.append(dict(seed=s,method=method,lag=lag,pre=int(good[:8].sum()),post=int(good[8:].sum())))
    return rows
if __name__=='__main__':
    with mp.get_context('fork').Pool(4) as pool:
        write('pair.csv',sum(pool.map(test,SEEDS),[]))
