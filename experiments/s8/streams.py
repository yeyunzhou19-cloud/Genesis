"""Chronological scoring. Predictions at t can only access verified labels through t-lag."""
from model import *
B,T=1024,40
WINDOWS=((0,8),(8,12),(12,16),(16,24),(24,28),(28,32),(32,40))
METHODS=('vote','frozen','rolling','cmm','bayes')
BANK=((torch.arange(256)[:,None]>>torch.arange(8))&1).float()
def codes(history):
    return (history.long()*(1<<torch.arange(H))).sum(-1)

def generate(n,regime):
    g=torch.Generator().manual_seed(90100+n)
    # Distinct addresses sampled without replacement within each query.
    ids=torch.cat([torch.rand((B,2048),generator=g).topk(n).indices for _ in range(T)]).view(T,B,n)
    k=pools[1][ids]
    assert (k.gt(0).sum(-1)%2==1).all()
    qid=torch.randint(n,(T,B),generator=g)
    r=torch.arange(T)[:,None],torch.arange(B)[None,:],qid
    q=k[r]
    v=torch.randint(2,(T,B,n),generator=g)
    y=v[r]
    p=torch.tensor([.95,.55,.55])[torch.rand((B,3),generator=g).argsort(1)]
    rates=p.expand(T,-1,-1).clone()
    if regime=='shift':
        rates[8:24]=p.roll(1,1)
        rates[24:]=p.roll(2,1)
    past=(torch.rand((B,3,H),generator=g)<p[:,:,None]).float()
    wrong=torch.rand((T,B,n,3),generator=g)>=rates[:,:,None,:]
    obs=2*(v[:,:,:,None]^wrong.long()).float()-1
    feedback=(obs[r].gt(0)==y[:,:,None]).float()
    assert torch.equal(feedback,1-wrong[r].float())
    return k,q,y,obs,past,feedback

def histories(past,feedback,lag):
    # lag=1 means immediate feedback AFTER each answer; lag=5 has four extra unanswered rounds.
    complete=torch.cat([past,feedback.permute(1,2,0)],-1).unfold(-1,H,1).permute(2,0,1,3)
    end=(torch.arange(len(feedback))+1-lag).clamp_min(0)
    return complete[end]

def logits(method,m,bank,h):
    if method=='vote':
        return torch.zeros(h.shape[:-1])
    if method=='cmm':
        return bank[codes(h)]
    if method=='bayes':
        # Domain-informed comparator: exactly one source at .95 and two at .55.
        count=h.sum(-1)
        ll=count*torch.log(torch.tensor(.95/.55))+(H-count)*torch.log(torch.tensor(.05/.45))
        return (.55+.4*ll.softmax(-1)).logit().log()
    return m.trust(h.mean(-1,keepdim=True)).squeeze(-1)

def predict(v,z):
    return (v*z.softmax(-1)).sum(-1)>0

@torch.inference_mode()
def evaluate(s):
    m,t=lookup(s),load(s)
    bank=t(BANK)
    assert torch.isfinite(bank).all()
    rows,repairs,detect=[],[],[]
    for n in (4,16):
        for regime in ('stable','shift'):
            k,q,y,obs,past,f=generate(n,regime)
            v=retrieve(m,k,q,obs)
            for lag in (1,5,99):
                hist=histories(past,f,lag)
                assert torch.equal(hist[0],past)
                assert torch.equal(hist[-1],past) if lag==99 else torch.equal(hist[-1,...,-1],f[T-1-lag])
                if lag==1:
                    torch.testing.assert_close(bank[codes(hist[0,:32])],t(hist[0,:32]),atol=2e-5,rtol=1e-5)
                for method in METHODS:
                    h=past[None].expand_as(hist) if method=='frozen' else hist
                    z=logits(method,m,bank,h)
                    pred=predict(v,z)
                    ok=pred==y
                    if method=='cmm':
                        # Non-negative source weights cannot reverse a unanimous signed vote.
                        agree=(v>0).all(-1)|(v<0).all(-1)
                        fast=(v[:,:,0]>0).clone()
                        fast[~agree]=predict(v[~agree],logits(method,m,bank,h[~agree]))
                        assert torch.equal(fast,pred)
                    if method in ('rolling','cmm','bayes'):
                        # Fixed review anchor at t=8, not a change signal passed to the model.
                        best=z[8].argmax(1)
                        anchor=z[9:24].gather(2,best[None,:,None].expand(15,-1,-1)).squeeze(-1)
                        flag=(z[9:24].amax(-1)-anchor)>1.
                        alarm=flag[1:]&flag[:-1]
                        first=alarm.long().argmax(0)+2
                        detect.append(dict(seed=s,keys=n,regime=regime,lag=lag,method=method,
                             alarms=int(alarm.any(0).sum()),sum_delay=int(first[alarm.any(0)].sum())))
                    for lo,hi in WINDOWS:
                        rows.append(dict(seed=s,keys=n,regime=regime,lag=lag,method=method,
                           begin=lo,end=hi,total=(hi-lo)*B,correct=int(ok[lo:hi].sum()),
                           bypass=int(agree[lo:hi].sum()) if method=='cmm' else ''))
                    # Retrospective reconstruction without the original answer.
                    if regime=='shift':
                        for start in (8,24):
                            # Exclude this query from the same episode feedback entirely.
                            rv,ry=v[start],y[start]
                            end=start+12
                            cut=max(0,end+1-lag)
                            reports=torch.cat([f[:min(start,cut)],f[start+1:cut]],0)
                            latest=torch.cat([past,reports.permute(1,2,0)],-1)[...,-H:]
                            if method=='frozen':
                                latest=past
                            before=ok[start]
                            after=predict(rv,logits(method,m,bank,latest))==ry
                            repairs.append(dict(seed=s,keys=n,lag=lag,method=method,start=start,
                                before=int(before.sum()),after=int(after.sum()),fixed=int((~before&after).sum()),
                                broken=int((before&~after).sum())))
    print('done',s,flush=True)
    return rows,repairs,detect

if __name__=='__main__':
    with mp.get_context('fork').Pool(4) as pool:
        result=pool.map(evaluate,SEEDS)
    for i,path in enumerate(('streams.csv','repairs.csv','alarms.csv')):
        write(path,sum([r[i] for r in result],[]))
