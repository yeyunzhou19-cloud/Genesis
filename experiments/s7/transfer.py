"""S7 B/C/D: separate differentiable address lookup, source calibration and retention probe."""
from replay import torch,nn,write,OUT,SEEDS,mp
import sys
bits=(torch.arange(4096)[:,None]>>torch.arange(12))&1
pools=[bits[bits.sum(1)%2==k].float()*2-1 for k in (0,1)]
assert all(len(p)==2048 for p in pools)
def generate(g,b,n,test=False):
    ids=torch.rand((b,2048),generator=g).topk(n).indices
    keys=pools[int(test)][ids]
    vals=torch.randint(2,(b,n),generator=g)
    i=torch.randint(n,(b,),generator=g)
    q=keys[torch.arange(b),i]
    y=vals[torch.arange(b),i]
    p=torch.tensor([.95,.55,.55])[torch.rand((b,3),generator=g).argsort(1)]
    hist=(torch.rand((b,3,8),generator=g)<p[:,:,None]).float().mean(-1)
    correct=torch.rand((b,n,3),generator=g)<p[:,None]
    obs=2*(vals[:,:,None]^(~correct).long()).float()-1
    return keys,q,y,p,hist,obs,2*vals.float()-1
class Lookup(nn.Module):
    def __init__(self):
        super().__init__()
        self.proj=nn.Linear(12,12,bias=False)
        self.trust=nn.Sequential(nn.Linear(1,12),nn.Tanh(),nn.Linear(12,1))
    def forward(self,k,q,h,obs):
        a=-((self.proj(k)-self.proj(q)[:,None])**2).sum(2)
        src=self.trust(h[:,:,None]).squeeze(-1)
        return (a.softmax(1)*((src.softmax(1)[:,None]*obs).sum(2))).sum(1)*3

def access(g,b,shift=False):
    # Past 32 requests for eight keys. Future either continues the latest regime or changes.
    hot=torch.rand((b,3,8),generator=g).pow(4)
    a,c,d=[v/v.sum(1,keepdim=True) for v in hot.unbind(1)]
    def sample(p,n):
        return torch.multinomial(p,n,replacement=True,generator=g)
    past=torch.cat([sample(a,24),sample(c,8)],1)
    future=sample(d if shift else c,8)
    opened=nn.functional.one_hot(past,8).float().transpose(1,2)
    freq=opened.sum(-1)
    last=(opened*torch.arange(1,33)).amax(-1)
    features=torch.stack([freq/32,last/32,opened[:,:,24:].sum(-1)/8,opened[:,:,28:].sum(-1)/4],-1)
    return features,future

def run(seed):
    torch.manual_seed(seed)
    model=Lookup()
    rank=nn.Sequential(nn.Linear(4,16),nn.ReLU(),nn.Linear(16,1))
    gen=torch.Generator().manual_seed(seed+1700)
    opt=torch.optim.AdamW([*model.parameters(),*rank.parameters()],lr=.015)
    path=OUT/f'transfer-{seed}.pt'
    if '--eval' in sys.argv:
        a,b=torch.load(path,weights_only=True)
        model.load_state_dict(a)
        rank.load_state_dict(b)
    else:
        for _ in range(300):
            k,q,y,p,h,obs,_=generate(gen,64,4)
            f,target=access(gen,64)
            score=rank(f).squeeze(-1)
            loss=nn.functional.binary_cross_entropy_with_logits(model(k,q,h,obs),y.float())
            loss=loss-score.log_softmax(1).gather(1,target).mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
        torch.save((model.state_dict(),rank.state_dict()),path)
    rows=[]
    with torch.no_grad():
        for n in (4,8,16):
            g=torch.Generator().manual_seed(12000+n)
            k,q,y,p,h,obs,v=generate(g,4096,n,True)
            match=(q[:,None]==k).all(-1)
            assert match.sum()==len(q) and (q>0).sum(1).remainder(2).eq(1).all()
            selected=obs[match]
            for cond,values in [('stable',obs),('swapped',obs.roll(1,2))]:
                exact=values[match]
                scores={'learned':model(k,q,h,values),'vote':exact.sum(1),
                        'blind':model(k,q,torch.zeros_like(h),values),
                        'history':exact.gather(1,h.argmax(1)[:,None]).flatten(),
                        'known_rates':exact.gather(1,(p if cond=='stable' else p.roll(1,1)).argmax(1)[:,None]).flatten()}
                if cond=='stable':
                    scores['clean']=model(k,q,h,v[:,:,None].expand(-1,-1,3))
                for name,s in scores.items():
                    rows.append(dict(seed=seed,task='lookup',condition=cond,size=n,method=name,
                                  hits=int(((s>0)==y).sum()),total=len(q)))
        for shift in (False,True):
            g=torch.Generator().manual_seed(20261)
            f,target=access(g,4096,shift)
            for name,s in [('learned',rank(f).squeeze(-1)),('lfu',f[:,:,0]),('lru',f[:,:,1]),('recent8',f[:,:,2])]:
                keep=s.topk(4).indices
                hits=(keep[:,:,None]==target[:,None]).any(1)
                rows.append(dict(seed=seed,task='retain',condition='shift' if shift else 'stable',
                             size=8,method=name,hits=int(hits.sum()),total=hits.numel()))
    return rows

if __name__=='__main__':
    with mp.get_context('fork').Pool(5) as pool:
        write('transfer.csv',sum(pool.map(run,SEEDS),[]))
