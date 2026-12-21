"""Mixed-depth training, sharing the S16 CTM architecture and sample sequence."""
from pathlib import Path
import sys,hashlib,json,csv
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'s16'))
from depth import Model,TRAIN,book,encode,torch,nn,F,STEPS,B,L,V,VOCAB,get_context
from evaluate16 import load as specialist

def excerpt(num,title,length):
    text=book(num)
    i=text.index(title)
    return text[i:i+length+1]
CAL=excerpt(23962,'第九〇回',4800)
TEST={'same':excerpt(23962,'第九五回',4800),'cross':excerpt(23950,'第十回',4800)}
SEEDS=(42,43)
assert all(len(doc)==4801 for doc in (CAL,*TEST.values()))
def save(name,rows):
    with (ROOT/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def initial(net,n):
    return tuple(v.expand(n,*v.shape[1:]) for v in net.cell.initialize_state())

def train(seed):
    torch.manual_seed(seed)
    model=Model('ctm')
    g=torch.Generator().manual_seed(42000+seed)
    gen=torch.Generator().manual_seed(17000+seed)
    windows=encode(TRAIN).unfold(0,L+1,1)
    opt=torch.optim.AdamW(model.parameters(),lr=.001)
    digest=hashlib.sha256()
    logs=[]
    for step in range(1,STEPS+1):
        idx=torch.randint(len(windows),(B,),generator=g)
        digest.update(idx.numpy().tobytes())
        batch=windows[idx]
        opt.zero_grad(set_to_none=True)
        state=initial(model,B)
        times=torch.tensor([1]*6+[2]*3+[4]*3)[torch.randperm(L,generator=gen)]
        out=[]
        for h,t in zip(model.emb(batch[:,:-1]).unbind(1),times.tolist()):
            z,state=model.cell(h,state)
            for _ in range(t-1):
                z,state=model.cell(torch.zeros_like(h),state)
            out.append(z)
        loss=F.cross_entropy(model.head(torch.stack(out,1)).flatten(0,1),batch[:,1:].flatten())
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        logs.append(dict(seed=seed,step=step,depths=''.join(map(str,times.tolist())),loss=loss.item()))
        if step%32==0:
            print(seed,step,float(loss.detach()),flush=True)
    prior=json.loads((ROOT.parent/'s16'/'runs'/f'ctm-2-{seed}.json').read_text())
    assert digest.hexdigest()==prior[-1]['sha']
    save(f'runs/train-{seed}.csv',logs)
    snapshot={k:v.half() if v.is_floating_point() else v for k,v in model.state_dict().items()}
    path=ROOT/'runs'/f'mixed-{seed}.pt'
    torch.save(snapshot,path)
    b=path.read_bytes()
    for i in range(0,len(b),524288):
        Path(f'{path}.{i//524288}').write_bytes(b[i:i+524288])
    (ROOT/'runs'/f'{seed}.sha256').write_text(hashlib.sha256(b).hexdigest()+'\n')

def load(s):
    import io
    m=Model('ctm')
    b=b''.join(p.read_bytes() for p in sorted((ROOT/'runs').glob(f'mixed-{s}.pt.?')))
    assert hashlib.sha256(b).hexdigest()==(ROOT/'runs'/f'{s}.sha256').read_text().strip()
    m.load_state_dict(torch.load(io.BytesIO(b),weights_only=True))
    return m.eval()

if __name__=='__main__':
    with get_context('fork').Pool(2) as pool:
        pool.map(train,SEEDS)
