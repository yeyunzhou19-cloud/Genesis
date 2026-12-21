"""Fit a cost-sensitive early exit on chapter 90 only. No labels needed at inference."""
from dynamic import *
POLICIES=('one','two','four','random','confidence','gain','s16_1','s16_2','s16_4')

def batches(text):
    seq=encode(text)
    return seq[:-1].view(-1,L),seq[1:].view(-1,L)

def features(z,logits):
    p=logits.softmax(-1)
    v=p.topk(2).values
    entropy=-(p*p.clamp_min(1e-12).log()).sum(-1,keepdim=True)
    return torch.cat([v,entropy,z],-1)

def choose(f,w,cost):
    extra=f@w
    extra=extra-cost*torch.tensor([1.,3.])
    return torch.cat([torch.zeros_like(extra[:,:1]),extra],1).argmax(1)

@torch.no_grad()
def calibrate(seed):
    model=load(seed)
    x,y=batches(CAL)
    feats=[]
    gains=[]
    g=torch.Generator().manual_seed(8000+seed)
    state=initial(model,len(x))
    for h,label in zip(model.emb(x).unbind(1),y.unbind(1)):
        states=[]
        losses=[]
        for step in range(1,5):
            z,state=model.cell(h if step==1 else torch.zeros_like(h),state)
            if step in (1,2,4):
                states.append(state)
                logits=model.head(z)
                if step==1:
                    feats.append(features(z,logits))
                losses.append(F.cross_entropy(logits,label,reduction='none'))
        gains.append(torch.stack([losses[0]-losses[i] for i in (1,2)],1))
        j=int(torch.randint(4,(1,),generator=g))
        state=states[[0,0,1,2][j]]
    f=torch.cat(feats)
    valid=y.T.flatten()!=0
    f=f[valid]
    target=torch.cat(gains)[valid]
    mu=f.mean(0)
    std=f.std(0).clamp_min(1e-5)
    a=(f-mu)/std
    a=torch.cat([a,torch.ones(len(a),1)],1)
    penalty=500*torch.eye(a.shape[1])
    penalty[-1,-1]=0
    w=torch.linalg.solve(a.T@a+penalty,a.T@target)
    lo,hi=0.,10.
    for _ in range(26):
        c=(lo+hi)/2
        depth=torch.tensor([1.,2.,4.])[choose(a,w,c)].mean().item()
        if depth>2:
            lo=c
        else:
            hi=c
    out=dict(mu=mu,std=std,w=w,cost=hi,thresholds=torch.quantile(f[:,0],torch.tensor([.25,.50])))
    torch.save(out,ROOT/'runs'/f'gate-{seed}.pt')
    return out

class Engine:
    def __init__(self,seed):
        self.gate=torch.load(ROOT/'runs'/f'gate-{seed}.pt',weights_only=True)
        self.m=load(seed)
        self.special={f's16_{i}':specialist(f'ctm-{i}-{seed}-128') for i in (1,2,4)}
    def action(self,name,z,logits):
        if name=='confidence':
            a,b=self.gate['thresholds']
            p=logits.softmax(-1).amax(1)
            return 1+(p<a).long()*2+(p<b).long()
        f=(features(z,logits)-self.gate['mu'])/self.gate['std']
        f=torch.cat([f,torch.ones(len(f),1)],1)
        return torch.tensor([1,2,4])[choose(f,self.gate['w'],self.gate['cost'])]
    def step(self,name,m,h,state,rand):
        z,state=m.cell(h,state)
        if name in ('gain','confidence'):
            plan=self.action(name,z,m.head(z))
        elif name=='random':
            plan=rand
        else:
            t=int(name[-1]) if name.startswith('s16') else {'one':1,'two':2,'four':4}[name]
            plan=torch.full((len(h),),t)
        # On a single stream take the selected number of ticks without packing.
        if len(h)==1 or name not in ('gain','confidence','random'):
            for _ in range(int(plan[0])-1):
                z,state=m.cell(torch.zeros_like(h),state)
        else:
            for n in (2,3,4):
                active=(plan>=n).nonzero().flatten()
                if not len(active):
                    break
                sub=tuple(v[active] for v in state)
                new,sub=m.cell(torch.zeros_like(h[active]),sub)
                z[active]=new
                for dst,src in zip(state,sub):
                    dst[active]=src
        return z,state,plan

    def forward(self,name,x,random_plan):
        m=self.special.get(name,self.m)
        state=initial(m,len(x))
        zs,steps=[],[]
        for i,h in enumerate(m.emb(x).unbind(1)):
            z,state,plan=self.step(name,m,h,state,random_plan[:,i])
            zs.append(z)
            steps.append(plan)
        return m.head(torch.stack(zs,1)),torch.stack(steps,1)

def random_plan(n,seed):
    g=torch.Generator().manual_seed(seed)
    perm=torch.rand(n,L,generator=g).argsort(1)
    return torch.tensor([1]*6+[2]*3+[4]*3)[perm]

@torch.inference_mode()
def evaluate(seed):
    engine=Engine(seed)
    results=[]
    for doc,text in TEST.items():
        x,y=batches(text)
        r=random_plan(len(x),seed)
        for name in POLICIES:
            logits,plan=engine.forward(name,x,r)
            ok=y!=0
            correct=logits.argmax(-1)==y
            bits=F.cross_entropy(logits.flatten(0,1),y.flatten(),reduction='none').view_as(y)/0.69314718056
            han=torch.tensor(['\u4e00'<=c<='\u9fff' for c in text[1:]]).view_as(y)&ok
            for block in range(0,len(x),20):
                sl=slice(block,block+20)
                results.append(dict(seed=seed,doc=doc,policy=name,block=block//20,
                    n=int(ok[sl].sum()),hits=int((correct[sl]&ok[sl]).sum()),bits=float(bits[sl][ok[sl]].sum()),
                    han=int(han[sl].sum()),han_hits=int((han[sl]&correct[sl]).sum()),
                    one=int((plan[sl]==1).sum()),two=int((plan[sl]==2).sum()),four=int((plan[sl]==4).sum())))
    return results

def summarize(rows):
    out=[]
    for doc in TEST:
        for name in POLICIES:
            group=[r for r in rows if r['doc']==doc and r['policy']==name]
            def total(k):
                return sum(r[k] for r in group)
            n=sum(total(k) for k in ('one','two','four'))
            out.append(dict(doc=doc,policy=name,accuracy=round(100*total('hits')/total('n'),4),
               bpc=round(total('bits')/total('n'),4),han=round(100*total('han_hits')/total('han'),4),
               ticks=round((total('one')+2*total('two')+4*total('four'))/n,4),
               four_pct=round(100*total('four')/n,3)))
    return out

if __name__=='__main__':
    if '--fit' in sys.argv:
        for s in SEEDS:
            print(s,calibrate(s)['cost'],flush=True)
    rows=sum([evaluate(s) for s in SEEDS],[])
    save('blocks.csv',rows)
    save('summary.csv',summarize(rows))
