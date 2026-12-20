"""Follow-up intervention: matched extra training with independent vs repeated random bits."""
from evaluate import problems,write,measure
from experiment import *

def fit(job):
    treatment,s=job
    model=load_model('joint8',s)
    opt=optimizer(model)
    rng=torch.Generator().manual_seed(81200+s)
    rnd=torch.Generator().manual_seed(71300+s)
    for i in range(120):
        x,y=batch(rng)
        n=(2,4,6)[i%3]
        noise=x[:,-1:,:].expand(-1,n,-1).clone()
        noise[:,:,7]=-1
        noise[:,:,8]=0
        bits=torch.randint(2,(32,n),generator=rnd)*2-1
        noise[:,:,6]=bits if treatment=='iid' else bits[:,:1]
        update(model,opt,torch.cat((x[:,:5],noise,x[:,-1:]),1),y)
    torch.save(model.state_dict(),OUT/f'{treatment}-{s}.pt')
    return test(treatment,s)

@torch.no_grad()
def test(treatment,s):
    m=load_model('joint8',s,f'{treatment}-{s}').eval()
    rows=[]
    for condition in ('clean','opposite','repeat','same8','random8','capacity'):
        if condition in ('same8','random8'):
            x,y=problems(4,'repeat')
            x=x.clone()
            if condition=='same8':
                x[:,5:-1,6]*=-1
            else:
                x[:,5:-1,6]=2*torch.randint(2,(len(x),8),generator=torch.Generator().manual_seed(31415))-1
            hits=(torch.cat([m(b) for b in x.split(256)]).argmax(-1)==y).view(-1,4)
            r=dict(nq=len(x),correct=int(hits.sum()),groups=len(hits),exact=int(hits.all(1).sum()))
        else:
            r=measure(m,6 if condition=='capacity' else 4,condition)
        rows.append(dict(treatment=treatment,seed=s,condition=condition,
                     **{k:r[k] for k in ('nq','correct','groups','exact')}))
    print(treatment,s,flush=True)
    return rows

if __name__=='__main__':
    with mp.get_context('fork').Pool(6) as pool:
        rows=sum(pool.map(fit,[(a,s) for s in SEEDS for a in ('iid','repeated')],chunksize=1),[])
    write('robustness.csv',rows)
