"""S3 paired experiments. Upstream modules are external dependencies."""
import hashlib,sys,json,random,time
from pathlib import Path
import multiprocessing as mp
import numpy as np
import torch
from torch import nn
torch.set_num_threads(1)
ROOT=Path(__file__).resolve().parent
for line in (ROOT/'deps.sha256').read_text().splitlines():
    digest,name=line.split()
    assert hashlib.sha256((ROOT/'deps'/name).read_bytes()).hexdigest()==digest
sys.path.insert(0,str(ROOT/'deps'))
from models.cells.ctm import ContinuousThoughtMachine
from models.cells.cmm import ContinuousMemoryMachine
OUT=Path('runs')
JOBS=[(mode,kind,s) for mode in ('full','stream') for s in (42,43,44) for kind in ('cmm','off','ctm')]
def labels(x):
    return (x<0).long().cumsum(1)%2

def data():
    ids=torch.randperm(65536,generator=torch.Generator().manual_seed(431))
    x=((ids[:,None]>>torch.arange(16))&1).float()*2-1
    y=labels(x)
    assert torch.equal(y,(x.cumprod(1)<0).long())
    return x,y

class Network(nn.Module):
    def __init__(self,mode,kind,seed):
        super().__init__()
        torch.manual_seed(seed)
        np.random.seed(seed)
        random.seed(seed)
        self.width=16 if mode=='full' else 2
        args=dict(d_input=self.width,d_model=32,memory_length=4,dropout=0.)
        if kind=='ctm':
            self.cell=ContinuousThoughtMachine(**args)
        else:
            self.cell=ContinuousMemoryMachine(**args,num_long_term_memory_tokens=4,memory_update_gate=True)
            self.cell.memory_updater.exclude_ltm_tokens=(kind=='off')
        self.head=nn.Linear(32,self.width*2)
        with torch.no_grad():
            self(torch.ones(2,16))

    def forward(self,x,ticks=8):
        state=tuple(v.expand(len(x),*v.shape[1:]) for v in self.cell.initialize_state())
        inputs=[x]*ticks if self.width==16 else x.split(2,1)
        outputs=[]
        for part in inputs:
            z,state=self.cell(part,state)
            outputs.append(self.head(z).reshape(len(x),self.width,2))
        return torch.stack(outputs,1)

def train(job):
    mode,kind,seed=job
    tag='-'.join(map(str,job))
    model=Network(*job)
    initial=hashlib.sha256(b''.join(v.numpy().tobytes() for v in model.state_dict().values())).hexdigest()
    x,y=data()
    opt=torch.optim.AdamW(model.parameters(),lr=.001)
    rng=torch.Generator().manual_seed(seed+800)
    start=time.monotonic()
    samples=hashlib.sha256()
    with (OUT/(tag+'.jsonl')).open('w') as f:
        for i in range(1,1001):
            idx=torch.randint(6144,len(x),(64,),generator=rng)
            samples.update(idx.numpy().tobytes())
            opt.zero_grad()
            out=model(x[idx])
            logits=out[:,-1] if mode=='full' else out.flatten(1,2)
            loss=nn.functional.cross_entropy(logits.reshape(-1,2),y[idx].flatten())
            loss.backward()
            norm=nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
            opt.step()
            if i in (1,100,250,500,750,1000):
                print(json.dumps(dict(step=i,loss=loss.item(),norm=norm.item(),init=initial,
                   samples=samples.hexdigest(),params=sum(p.numel() for p in model.parameters()),
                   seconds=round(time.monotonic()-start,3))),file=f,flush=True)
    torch.save(model.state_dict(),OUT/(tag+'.pt'))
    print(tag,'done',flush=True)

if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    with mp.get_context('fork').Pool(int(sys.argv[1]) if len(sys.argv)>1 else 4) as pool:
        pool.map(train,JOBS,chunksize=1)
