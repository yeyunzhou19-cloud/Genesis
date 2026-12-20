"""Delayed copy and keyed retrieval. Train A then B versus matched interleaving."""
import csv,hashlib,itertools,json,sys
from pathlib import Path
import multiprocessing as mp
from parity import torch,nn,s3,KINDS,SEEDS
OUT=Path('memory')
JOBS=[(k,s,order) for s in SEEDS for k in KINDS for order in ('ab','mix')]

def examples(test,delay):
    # Hold out two cyclic orbits. Each key appears equally often at each position.
    orders=[p for p in itertools.permutations(range(4))
            if (((p[1]-p[0])%4==1)==test)]
    keys=torch.tensor(orders).repeat_interleave(16,0)
    vals=torch.tensor(list(itertools.product([0,1],repeat=4))).repeat(len(orders),1)
    assert len(keys)==(128 if test else 256)
    a=torch.zeros(len(keys),5+delay,7)
    a[:,:4,:4]=nn.functional.one_hot(keys,4)
    a[:,:4,4]=2*vals-1
    a[:,-1,6]=1
    b=a.repeat_interleave(4,0)
    b[:,-1,6]=0
    b[:,-1,5]=1
    b[:,-1,:4]=torch.eye(4).repeat(len(keys),1)
    answers=torch.zeros_like(vals).scatter(1,keys,vals).flatten()
    assert torch.equal(answers.reshape(-1,4).gather(1,keys),vals)
    return [(a,vals),(b,answers)]

class Memory(nn.Module):
    def __init__(self,k,s):
        super().__init__()
        torch.manual_seed(s)
        d=62 if k=='wide' else 32
        args=dict(d_input=7,d_model=d,memory_length=4,dropout=0.)
        if k=='wide':
            self.cell=s3.ContinuousThoughtMachine(**args)
        else:
            self.cell=s3.ContinuousMemoryMachine(**args,num_long_term_memory_tokens=4,memory_update_gate=True)
            self.cell.memory_updater.exclude_ltm_tokens=(k=='off')
        self.head=nn.Linear(d,8)
        with torch.no_grad():
            self(torch.zeros(2,6,7))

    def forward(self,x):
        st=tuple(v.expand(len(x),*v.shape[1:]) for v in self.cell.initialize_state())
        for inp in x.unbind(1):
            z,st=self.cell(inp,st)
        return self.head(z).reshape(len(x),4,2)

def fit(job):
    k,s,order=job
    tag=f'{k}-{s}-{order}'
    m=Memory(k,s)
    initial=hashlib.sha256(b''.join(v.numpy().tobytes() for v in m.state_dict().values())).hexdigest()
    tasks=examples(False,1)
    rng=[torch.Generator().manual_seed(100*s+t) for t in range(2)]
    digests=[hashlib.sha256(),hashlib.sha256()]
    opt=torch.optim.AdamW(m.parameters(),lr=.001)
    with (OUT/(tag+'.jsonl')).open('w') as log:
        for i in range(800):
            t=i//400 if order=='ab' else i%2
            x,y=tasks[t]
            idx=torch.randint(len(x),(32,),generator=rng[t])
            digests[t].update(idx.numpy().tobytes())
            opt.zero_grad()
            logits=m(x[idx])
            loss=nn.functional.cross_entropy((logits[:,0] if t else logits).reshape(-1,2),y[idx].flatten())
            loss.backward()
            nn.utils.clip_grad_norm_(m.parameters(),1.,error_if_nonfinite=True)
            opt.step()
            if i+1 in (1,100,400,500,800):
                print(json.dumps(dict(step=i+1,task=t,loss=loss.item(),init=initial,
                      params=sum(p.numel() for p in m.parameters()),samples=[h.hexdigest() for h in digests])),file=log,flush=True)
            if i+1==800 or (i+1==400 and order=='ab'):
                torch.save(m.state_dict(),OUT/f'{tag}-{i+1}.pt')
    print(tag,flush=True)

if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    with mp.get_context('fork').Pool(int(sys.argv[1]) if len(sys.argv)>1 else 6) as pool:
        pool.map(fit,sorted(JOBS,key=lambda j:j[0]=='wide'),chunksize=1)
