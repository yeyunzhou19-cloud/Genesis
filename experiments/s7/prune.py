"""Compare the full graph with a truly slot-only module; report medians, not FLOPs."""
from replay import ex,torch,SEEDS,load_model,problems,write,OUT
from time import perf_counter_ns
from statistics import median

@torch.inference_mode()
def run():
    rows=[]
    for s in SEEDS:
        full=load_model('joint8',s,f'repeated-{s}').eval()
        small=ex.Net('slots8',s).eval()
        small.load_state_dict({k:v for k,v in full.state_dict().items() if k in small.state_dict()})
        assert not hasattr(small,'cell')
        torch.save(small.state_dict(),OUT/f'compact-{s}.pt')
        for cond in ('clean','repeat'):
            x,y=problems(4,cond)
            torch.testing.assert_close(small(x),full(x,ablate='core'))
            for b in (1,64):
                ts=[[],[]]
                models=(full,small)
                for rep in range(24):
                    for i in ((0,1) if rep%2==0 else (1,0)):
                        tic=perf_counter_ns()
                        models[i](x[:b])
                        elapsed=perf_counter_ns()-tic
                        if rep>=4:
                            ts[i].append(elapsed/1e6)
                for name,m,samples in zip(('full','compact'),models,ts):
                    h=(m(x).argmax(1)==y).view(-1,4)
                    rows.append(dict(seed=s,condition=cond,model=name,batch=b,
                           params=sum(p.numel() for p in m.parameters()),ms=round(median(samples),6),
                           exact=int(h.all(1).sum()),correct=int(h.sum())))
    write('prune.csv',rows)
if __name__=='__main__':
    run()
