"""Test whether post-switch robustness survives actual removal of the recurrent core."""
import combined as c
from replay import ex,SEEDS,OUT,torch,write,mp

@torch.no_grad()
def score(seed):
    full=torch.load(OUT/f'augmented-{seed}.pt',weights_only=True)
    small=ex.Net('slots8',seed)
    small.load_state_dict({k:full[k] for k in small.state_dict()})
    rows=[]
    seen=c.problems()[0][:,:4,:6].argmax(2).unique(dim=0)
    p=c.orders(4,True)
    p=p[~(p[:,None]==seen).all(-1).any(1)]
    keys=p.repeat_interleave(64,0)
    vals=torch.tensor(list(c.itertools.product([0,1],repeat=4))).repeat(60,1).repeat_interleave(4,0)
    q=torch.arange(4).repeat(960)
    for task in (0,1):
        for condition in ('clean','repeat'):
            x,y=c.make(keys,vals,q,torch.full_like(q,-1),8 if condition=='repeat' else 1,task)
            if condition=='clean':
                x[:,-2]=0
            h=(small(x).argmax(1)==y).view(-1,4)
            rows.append(dict(policy='compact',seed=seed,task=task,condition=condition,correct=int(h.sum()),exact=int(h.all(1).sum())))
    return rows
if __name__=='__main__':
    write('ablate.csv',sum(map(score,SEEDS),[]))
