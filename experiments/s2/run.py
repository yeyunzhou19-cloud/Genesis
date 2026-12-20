"""S2: train independent models, save both predeclared endpoints."""
from pathlib import Path
import sys, json, time, random, ast, argparse, hashlib, multiprocessing as mp
import numpy as np
import torch
from torch import nn

UP = Path(__file__).resolve().parent.parent/'s1'/'upstream'
sys.path.insert(0,str(UP))
from tasks.parity.utils import prepare_model
from utils.losses import parity_loss
torch.set_num_threads(1)
JOBS=[(kind,seed,t) for t in (32,16,8) for kind in ('ctm','lstm') for seed in (42,43,44)]
OUT=Path('runs')
def init(kind,seed,ticks):
    torch.manual_seed(seed)
    random.seed(seed)
    np.random.seed(seed)
    src=UP/'tasks/parity/train.py'
    node=next(n for n in ast.parse(src.read_text()).body if getattr(n,'name','')=='parse_args')
    scope={'argparse':argparse}
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(src),'exec'),scope)
    old=sys.argv
    sys.argv=[str(src)]
    try:
        a=scope['parse_args']()
    finally:
        sys.argv=old
    vars(a).update(model_type=kind,seed=seed,d_model=64,d_input=32,heads=2,
        n_synch_out=12,n_synch_action=12,iterations=ticks,memory_length=5,
        memory_hidden_dims=4,parity_sequence_length=16,out_dims=32)
    model=prepare_model([16,2],a,'cpu')
    model(torch.ones(2,16))
    return model

def data():
    ids=torch.randperm(65536,generator=torch.Generator().manual_seed(431))
    x=((ids[:,None]>>torch.arange(16))&1).float()*2-1
    y=(x<0).long().cumsum(1)%2
    assert torch.equal(y,(x.cumprod(1)<0).long())
    return x,y

def train(job):
    kind,seed,t=job
    name=f'{kind}-{seed}-{t}'
    model=init(*job)
    opt=torch.optim.AdamW(model.parameters(),lr=.001)
    x,y=data()
    g=torch.Generator().manual_seed(seed+800)
    start=time.monotonic()
    prefix=hashlib.sha256()
    initial=hashlib.sha256(b''.join(p.detach().numpy().tobytes() for p in model.parameters())).hexdigest()
    with (OUT/(name+'.jsonl')).open('w') as log:
        for step in range(1,1001):
            idx=torch.randint(4096,65536,(64,),generator=g)
            prefix.update(idx.numpy().tobytes())
            opt.zero_grad()
            p,c,_=model(x[idx])
            loss,_=parity_loss(p.reshape(64,16,2,t),c,y[idx],use_most_certain=kind=='ctm')
            loss.backward()
            norm=nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
            opt.step()
            if step in (1,100,250,500,750,1000):
                print(json.dumps(dict(step=step,loss=loss.item(),grad=norm.item(),init=initial,
                    samples=prefix.hexdigest(),seconds=round(time.monotonic()-start,3))),file=log,flush=True)
            if step in (8000//t,1000):
                torch.save(model.state_dict(),OUT/f'{name}-{step}.pt')
    print(name,'done',flush=True)

if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    with mp.get_context('fork').Pool(int(sys.argv[1]) if len(sys.argv)>1 else 4) as pool:
        pool.map(train,JOBS,chunksize=1)
