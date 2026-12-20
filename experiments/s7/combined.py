"""Post-hoc stress rehearsal. Compare matched random replay on the other S6 orders."""
from replay import *
from experiment import orders,make
import itertools

def fit(s):
    m=load_model('joint8',s,f'repeated-{s}')
    opt=optimizer(m)
    xx,yy=old(s)
    g=torch.Generator().manual_seed(900+s)
    sampler=torch.Generator().manual_seed(4200+s)
    rand=torch.Generator().manual_seed(8700+s)
    history=json.loads((OUT/f'random-{s}.json').read_text())
    stream=hashlib.sha256()
    for i in range(200):
        x,y=batch(g,task=1)
        stream.update(x.numpy().tobytes()+y.numpy().tobytes())
        idx=torch.multinomial(torch.ones(256),4,replacement=False,generator=sampler)
        assert idx.tolist()==history['indices'][4*i:4*i+4]
        x=torch.cat([x,xx[idx]])
        y=torch.cat([y,yy[idx]])
        if i%2:
            n=(2,4,6)[(i//2)%3]
            noise=x[:,-1:,:].expand(-1,n,-1).clone()
            noise[:,:,7]=-1
            noise[:,:,8:]=0
            noise[:,:,6]=2*torch.randint(2,(len(x),1),generator=rand)-1
            x=torch.cat([x[:,:5],noise,x[:,-1:]],1)
        update(m,opt,x,y)
    assert stream.hexdigest()==history['stream']
    torch.save(m.state_dict(),OUT/f'augmented-{s}.pt')
    print(s,flush=True)

@torch.no_grad()
def verify(job):
    k,s=job
    model=ex.Net('joint8',s)
    model.load_state_dict(torch.load(OUT/f'{k}-{s}.pt',weights_only=True))
    model.eval()
    seen=problems()[0][:,:4,:6].argmax(2).unique(dim=0)
    p=orders(4,True)
    p=p[~(p[:,None]==seen).all(-1).any(1)]
    assert len(p)==60
    keys=p.repeat_interleave(64,0)
    vals=torch.tensor(list(itertools.product([0,1],repeat=4))).repeat(60,1).repeat_interleave(4,0)
    q=torch.arange(4).repeat(960)
    rows=[]
    for task in (0,1):
        for cond in ('clean','repeat'):
            x,y=make(keys,vals,q,torch.full_like(q,-1),8 if cond=='repeat' else 1,task)
            if cond=='clean':
                x[:,-2]=0
            logits=torch.cat([model(b) for b in x.split(256)])
            assert torch.isfinite(logits).all()
            h=(logits.argmax(1)==y).view(-1,4)
            rows.append(dict(policy=k,seed=s,task=task,condition=cond,correct=int(h.sum()),exact=int(h.all(1).sum())))
    return rows

if __name__=='__main__':
    with mp.get_context('fork').Pool(6) as pool:
        if '--eval' not in sys.argv:
            pool.map(fit,SEEDS)
        rows=sum(pool.map(verify,[(k,s) for k in ('random','augmented','learned','loss') for s in SEEDS],chunksize=1),[])
    write('combined.csv',rows)
