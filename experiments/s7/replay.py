"""S7-E/F: forecast old-task errors on other seeds. Fixed replay budget."""
from pathlib import Path
import sys,json,hashlib
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'s6'))
import experiment as ex
ex.OUT=ROOT.parent/'s6'/'runs'
from experiment import torch,nn,SEEDS,batch,load_model,optimizer,update,mp
from evaluate import problems,write
OUT=ROOT/'runs'
POL=('none','random','loss','learned')

def old(s):
    g=torch.Generator().manual_seed(300+s)
    return tuple(torch.cat(v) for v in zip(*(batch(g) for _ in range(8))))

def predictor():
    return nn.Sequential(nn.Linear(7,16),nn.Tanh(),nn.Linear(16,1))

@torch.no_grad()
def features(m,x,y,progress,prev):
    p=m(x).softmax(1).gather(1,y[:,None]).flatten()
    f=torch.stack([p,p-prev,x[:,-2,7],x[:,4,7],x[:,:4,6].mean(1),
                   y.float(),torch.full_like(p,progress)],1)
    return f,p

def fit_policy(s):
    samples=[torch.load(OUT/f'forecast-{k}.pt',weights_only=True) for k in SEEDS if k!=s]
    x,y=[torch.cat(t) for t in zip(*samples)]
    torch.manual_seed(s+710)
    net=predictor()
    opt=torch.optim.AdamW(net.parameters(),lr=.018)
    for _ in range(150):
        opt.zero_grad()
        loss=nn.functional.binary_cross_entropy_with_logits(net(x).flatten(),y)
        loss.backward()
        opt.step()
    torch.save(net.state_dict(),OUT/f'policy-{s}.pt')
    return net.eval()

def adapt(job):
    pol,s=job
    m=load_model('joint8',s,f'repeated-{s}')
    opt=optimizer(m)
    xx,yy=old(s)
    net=fit_policy(s) if pol=='learned' else None
    g=torch.Generator().manual_seed(900+s)
    sampler=torch.Generator().manual_seed(4200+s)
    prev=torch.ones(len(yy))
    ff,labels=[],[]
    stream=hashlib.sha256()
    replayed=[]
    for t in range(200):
        if t%10==0:
            f,prev=features(m,xx,yy,t/200,prev)
            ff.append(f)
            if pol=='loss':
                weights=(1-prev).clamp_min(.001)
            elif pol=='learned':
                weights=net(f).detach().flatten().sigmoid().clamp_min(.001)
            else:
                weights=torch.ones_like(prev)
        x,y=batch(g,task=1)
        stream.update(x.numpy().tobytes()+y.numpy().tobytes())
        if pol!='none':
            idx=torch.multinomial(weights,4,replacement=False,generator=sampler)
            replayed.extend(idx.tolist())
            x=torch.cat([x,xx[idx]])
            y=torch.cat([y,yy[idx]])
        update(m,opt,x,y)
        if t%10==9 and pol=='none':
            with torch.no_grad():
                labels.append((m(xx).argmax(1)!=yy).float())
    if pol=='none':
        torch.save((torch.cat(ff),torch.cat(labels)),OUT/f'forecast-{s}.pt')
    torch.save(m.state_dict(),OUT/f'{pol}-{s}.pt')
    (OUT/f'{pol}-{s}.json').write_text(json.dumps(dict(stream=stream.hexdigest(),indices=replayed))+'\n')
    print(pol,s,flush=True)

def evaluate(job):
    pol,s=job
    if pol=='start':
        m=load_model('joint8',s,f'repeated-{s}')
    else:
        m=ex.Net('joint8',s)
        m.load_state_dict(torch.load(OUT/f'{pol}-{s}.pt',weights_only=True))
    m.eval()
    rows=[]
    with torch.no_grad():
        for task in (0,1):
            for cond in ('clean','repeat','random'):
                x,y=problems(4,'clean' if cond=='clean' else 'repeat',task)
                if cond=='random':
                    x=x.clone()
                    x[:,5:-1,6]=2*torch.randint(2,(len(x),8),generator=torch.Generator().manual_seed(31415))-1
                logits=torch.cat([m(b) for b in x.split(256)])
                assert torch.isfinite(logits).all()
                h=(logits.argmax(1)==y).view(-1,4)
                rows.append(dict(policy=pol,seed=s,task=task,condition=cond,correct=int(h.sum()),exact=int(h.all(1).sum())))
    return rows

if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    with mp.get_context('fork').Pool(7) as pool:
        if '--eval' not in sys.argv:
            pool.map(adapt,[('none',s) for s in SEEDS])
            pool.map(adapt,[(p,s) for s in SEEDS for p in POL[1:]],chunksize=1)
        rows=sum(pool.map(evaluate,[(p,s) for p in ('start',)+POL for s in SEEDS],chunksize=1),[])
    write('replay.csv',rows)
