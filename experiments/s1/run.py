import os,sys,time,random,json,resource,argparse,ast
import numpy as np
import torch
sys.path.insert(0,'upstream')
from tasks.parity.utils import prepare_model
from utils.losses import parity_loss
torch.set_num_threads(1)
kind,seed,mode=sys.argv[1:]
seed=int(seed)
torch.manual_seed(seed)
np.random.seed(seed)
random.seed(seed)
src='upstream/tasks/parity/train.py'
node=next(n for n in ast.parse(open(src).read()).body if getattr(n,'name','')=='parse_args')
exec(compile(ast.Module(body=[node],type_ignores=[]),src,'exec'))
sys.argv=[src]
a=parse_args()
a.model_type=kind
a.seed=seed
smoke=mode=='smoke'
if not smoke:
    a.d_model=64
    a.d_input=32
    a.heads=2
    a.n_synch_out=a.n_synch_action=12
    a.iterations=8
    a.memory_length=5
    a.memory_hidden_dims=4
    a.parity_sequence_length=16
n=a.parity_sequence_length
a.out_dims=2*n
model=prepare_model([n,2],a,'cpu')
def decode(x):
    return (x<0).long().cumsum(1)%2
g=torch.Generator().manual_seed(seed+800)
if not smoke:
    ids=torch.randperm(2**n,generator=torch.Generator().manual_seed(431))
    X=((ids[:,None]>>torch.arange(n))&1).float()*2-1
    Y=decode(X)
    assert torch.equal(Y, (X.cumprod(1)<0).long())
def forward(x,y):
    p,c,_=model(x)
    p=p.reshape(len(x),n,2,-1)
    loss,t=parity_loss(p,c,y,use_most_certain=kind=='ctm')
    return loss,p.argmax(2)==y[:,:,None],t
model(torch.ones(2,n))
opt=torch.optim.AdamW(model.parameters(),lr=.001)
tag=f'{mode}_{kind}_{seed}'
print(tag,sum(p.numel() for p in model.parameters()),flush=True)
start=time.monotonic()
for step in range(1,(1 if smoke else 1000)+1):
    model.train()
    if smoke:
        x=torch.randint(2,(64,n),generator=g).float()*2-1
        y=decode(x)
    else:
        idx=torch.randint(2048,len(X),(64,),generator=g)
        x,y=X[idx],Y[idx]
    opt.zero_grad()
    micro=4 if smoke and kind=='ctm' else 64
    total=0.
    for xb,yb in zip(x.split(micro),y.split(micro)):
        part,_,_=forward(xb,yb)
        weighted=part*(len(xb)/len(x))
        weighted.backward()
        total+=weighted.detach().item()
    loss=torch.tensor(total)
    norm=torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
    opt.step()
    if step in [1,100,250,500,1000]:
        row=dict(step=step,train_batch_loss=loss.item(),norm=norm.item())
        if not smoke:
            with torch.no_grad():
                model.eval()
                chunks=[forward(X[i:i+128],Y[i:i+128]) for i in range(0,2048,128)]
                hits=torch.cat([c[1] for c in chunks])
                t=torch.cat([c[2] for c in chunks])
                selected=hits[torch.arange(len(t)),:,t]
                row.update(position=selected.float().mean().item(),exact=selected.all(1).sum().item(),by_position=selected.float().mean(0).tolist(),tick=hits.float().mean((0,1)).tolist(),final_exact=hits[:,:,-1].all(1).sum().item())
        row.update(seconds=time.monotonic()-start,rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        print(json.dumps(row),flush=True)
if not smoke:torch.save(model.state_dict(),tag+'.pt')
