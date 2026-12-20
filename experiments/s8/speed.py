"""Timing the trust stage only; address projection and history maintenance excluded."""
from streams import *
from time import perf_counter_ns
from statistics import median

@torch.inference_mode()
def bench():
    rows=[]
    k,q,y,obs,prior,feedback=generate(16,'shift')
    history=histories(prior,feedback,1)[20]
    for s in SEEDS:
        model,net=lookup(s),load(s)
        bank=net(BANK)
        torch.save(bank.clone(),OUT/f'table-{s}.pt')
        votes=retrieve(model,k[20],q[20],obs[20])
        for n in (1,256):
            h,v=history[:n],votes[:n]
            def direct():
                return predict(v,net(h))
            def table():
                return predict(v,bank[codes(h)])
            def adaptive():
                disagree=~((v>0).all(1)|(v<0).all(1))
                p=(v[:,0]>0).clone()
                if disagree.any():
                    p[disagree]=predict(v[disagree],bank[codes(h[disagree])])
                return p
            assert torch.equal(direct(),table()) and torch.equal(direct(),adaptive())
            timings={fn.__name__:[] for fn in (direct,table,adaptive)}
            for i in range(35):
                funcs=(direct,table,adaptive)
                for fn in funcs[i%3:]+funcs[:i%3]:
                    begin=perf_counter_ns()
                    fn()
                    ns=perf_counter_ns()-begin
                    if i>=5:
                        timings[fn.__name__].append(ns/1000)
            for name,values in timings.items():
                rows.append(dict(seed=s,batch=n,method=name,us=round(median(values),3)))
    write('timing.csv',rows)
if __name__=='__main__':
    bench()
