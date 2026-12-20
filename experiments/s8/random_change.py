"""Additional test. The scoring policy has no access to the change date."""
from streams import *
@torch.inference_mode()
def test(seed):
    m,t=lookup(seed),load(seed)
    bank=t(BANK)
    g=torch.Generator().manual_seed(67300)
    n=16
    # Use disjoint random episodes, drawn from the same odd-parity address pool.
    ids=torch.cat([torch.rand((B,2048),generator=g).topk(n).indices for _ in range(T)]).reshape(T,B,n)
    k=pools[1][ids]
    r=torch.arange(T)[:,None],torch.arange(B)[None,:],torch.randint(n,(T,B),generator=g)
    q=k[r]
    vals=torch.randint(2,(T,B,n),generator=g)
    y=vals[r]
    start=torch.randint(10,24,(B,),generator=g)
    rates=torch.tensor([.95,.55,.55])[torch.rand((B,3),generator=g).argsort(1)]
    prior=(torch.rand((B,3,H),generator=g)<rates[:,:,None]).float()
    random=torch.rand((T,B,n,3),generator=g)
    time=torch.arange(T)[:,None]
    rows=[]
    for regime in ('stable','shift'):
        changed=(time>=start) if regime=='shift' else torch.zeros(T,B,dtype=torch.bool)
        p=torch.where(changed[:,:,None],rates.roll(1,1),rates)
        obs=2*(vals[:,:, :,None]^(random>=p[:,:,None]).long()).float()-1
        votes=retrieve(m,k,q,obs)
        feedback=(obs[r].gt(0)==y[:,:,None]).float()
        for lag in (1,5,99):
            h=histories(prior,feedback,lag)
            core=logits('cmm',m,bank,h)
            rolling=logits('rolling',m,bank,h)
            # Post-hoc rule: favour the faster estimator if last two reports both failed
            # for the rolling leader, or if estimators disagree and last report failed.
            best=rolling.argmax(2)
            recent=h.gather(2,best[:,:,None,None].expand(-1,-1,1,H)).squeeze(2)
            rapid=(recent[:,:,-2:].sum(-1)==0)|((best!=core.argmax(2))&(recent[:,:,-1]==0))
            hybrid=torch.where(rapid[:,:,None],core,rolling)
            recent4=m.trust(h[:,:,:,-4:].mean(-1,keepdim=True)).squeeze(-1)
            recent6=m.trust(h[:,:,:,-6:].mean(-1,keepdim=True)).squeeze(-1)
            decay=2.**(torch.arange(8).float()/2)
            ema=m.trust(((h*decay).sum(-1,keepdim=True)/decay.sum())).squeeze(-1)
            for method,z in [('cmm',core),('rolling',rolling),('hybrid',hybrid),('recent4',recent4),('recent6',recent6),('exp',ema),('vote',torch.zeros_like(core))]:
                ok=predict(votes,z)==y
                # Continuously compare to the initial leader. No restarts after an alert.
                ref=z[0].argmax(1)
                flag=z.amax(2)-z.gather(2,ref[None,:,None].expand(T,-1,1)).squeeze(-1)>1
                alarm=flag & torch.roll(flag,1,0)
                alarm[0]=False
                first=torch.where(alarm,time,T).amin(0)
                pre=first<start
                detected=(first>=start)&(first<start+16)
                row=dict(seed=seed,regime=regime,lag=lag,method=method,
                         pre_alarm=int(pre.sum()),within16=int(detected.sum()),
                         ever=int((first<T).sum()),post_delay_sum=int((first-start)[detected].sum()))
                for lo,hi in [(0,4),(4,8),(8,16)]:
                    mask=(time>=start+lo)&(time<start+hi)
                    assert mask.sum()==B*(hi-lo)
                    row[f'hits{lo}']=int(ok[mask].sum())
                rows.append(row)
    return rows
if __name__=='__main__':
    with mp.get_context('fork').Pool(4) as pool:
        write('random.csv',sum(pool.map(test,SEEDS),[]))
