"""Episodic supervised utility learning, with no test-time weight updates."""
import csv
import json
import sys
from pathlib import Path
import torch
from torch import nn
from multiprocessing import get_context
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent/'s10'))
from review_s10 import Store, SEEDS

B, T, N = 1024, 24, 32
CASES = ('binary','four','switch','drift','copy','blind')
POLICIES = ('keep','a','b','agree','window4','ema','reset','shuffle','meta')
torch.set_num_threads(1)

def stream(g, n, t, case):
    def rand(*shape):
        return torch.rand(*shape, generator=g)
    rates = torch.tensor([.12,.55,.92])[torch.randint(3,(n,t,2),generator=g)]
    if case == 'four':
        rates = .15 + .8*rand(n,t,2)
    jumps = rand(n,t,2) < (.45 if case=='switch' else .09)
    for i in range(1,t):
        rates[:,i] = torch.where(jumps[:,i], rates[:,i], rates[:,i-1])
    probes = (rand(n,t,2)<rates).float()
    if case == 'blind':
        rates = 1-rates
    return probes, rates

def utilities(p):
    a,b = p.unbind(-1)
    keep = torch.full_like(a,.75)
    return torch.stack([keep,a,b,a*b+keep*(a+b-2*a*b)],-1)

class Controller(nn.Module):
    def __init__(self):
        super().__init__()
        self.cell = nn.GRU(2,24,batch_first=True)
        self.out = nn.Linear(24,4)

    def forward(self, x):
        return self.out(self.cell(x)[0]).sigmoid()

def train(seed):
    torch.manual_seed(seed)
    g = torch.Generator().manual_seed(31000+seed)
    model = Controller()
    opt = torch.optim.AdamW(model.parameters(),lr=.006)
    history = {}
    for i in range(600):
        x,p = stream(g,128,16,'binary')
        loss = (model(x)-utilities(p)).square().mean()
        opt.zero_grad()
        loss.backward()
        opt.step()
        if i in (0,99,299,599):
            history[i+1]=loss.item()
    torch.save(model.state_dict(),ROOT/'runs'/f'gru-{seed}.pt')
    (ROOT/'runs'/f'loss-{seed}.json').write_text(json.dumps(history)+'\n')

def decisions(model,x):
    n,t,_ = x.shape
    out = {name:torch.full((n,t),i) for i,name in enumerate(POLICIES[:4])}
    prefix = torch.cat([torch.zeros(n,1,2),x.cumsum(1)],1)
    end = torch.arange(1,t+1)
    start = (end-4).clamp_min(0)
    p = (prefix[:,end]-prefix[:,start]+1)/((end-start)[:,None]+2)
    out['window4'] = utilities(p).argmax(-1)
    past = torch.full((n,2),.5)
    ema = []
    for z in x.unbind(1):
        past = .75*past+.25*z
        ema.append(past)
    out['ema'] = utilities(torch.stack(ema,1)).argmax(-1)
    out['reset'] = model(x.reshape(-1,1,2)).argmax(-1).view(n,t)
    # Swap hidden states across banks only for this decision, retaining current controls.
    h = None
    shuffled = []
    for z in x.split(1,1):
        alt = h.roll(1,1) if h is not None else None
        y,_ = model.cell(z,alt)
        shuffled.append(model.out(y).argmax(-1))
        _,h = model.cell(z,h)
    out['shuffle'] = torch.cat(shuffled,1)
    out['meta'] = model(x).argmax(-1)
    return out

def episode(case):
    g = torch.Generator().manual_seed(944200 if case=='graph' else 920011+CASES.index(case))
    k = N if case=='graph' else (4 if case=='four' else 2)
    probes,p = stream(g,B,T,case)
    def noisy(y,prob):
        error = torch.rand(y.shape,generator=g)>=prob
        return (y+error*torch.randint(1,k,y.shape,generator=g))%k
    original = torch.randint(k,(B,N),generator=g)
    initial = noisy(original,.69)
    order = torch.rand(B,N,generator=g).argsort(1)
    truth = original
    rounds = []
    for t in range(T):
        if t and case=='drift':
            truth = noisy(truth,.96)
        idx = order[:,(torch.arange(3)+3*t)%N]
        y = truth.gather(1,idx)
        a,b = [noisy(y,p[:,t,j,None]) for j in range(2)]
        if case=='copy':
            b = a.clone()
        rounds.append((truth,idx,a,b))
    return probes,initial,original,rounds

def update(store,action,idx,a,b):
    mode = action[:,None]
    write = (mode==1)|(mode==2)|((mode==3)&(a==b))
    return store.promote(store.stage(idx,torch.where(mode==2,b,a),write))

@torch.inference_mode()
def evaluate(seed):
    model = Controller()
    model.load_state_dict(torch.load(ROOT/'runs'/f'gru-{seed}.pt',weights_only=True))
    model.eval()
    rows = []
    for case in CASES:
        x,initial,orig,rounds = episode(case)
        for name,actions in decisions(model,x).items():
            store = Store(initial)
            previous = None
            for t,(truth,idx,a,b) in enumerate(rounds):
                action = actions[:,t]
                before = store.value==truth
                log = update(store,action,idx,a,b)
                after = store.value==truth
                stable = (initial==orig)&(orig==truth)
                conflict = a!=b
                changed = log[-1]
                counts = action.bincount(minlength=4).tolist()
                rows.append(dict(seed=seed,case=case,policy=name,step=t+1,
                    before=int(before.sum()),after=int(after.sum()),
                    fixed=int((~before&after).sum()),damaged=int((before&~after).sum()),
                    retained=int((stable&after).sum()),eligible=int(stable.sum()),
                    conflicts=int(conflict.sum()),conflict_changes=int((conflict&changed).sum()),
                    switches=0 if previous is None else int((previous!=action).sum()),
                    **dict(zip(('skip','use_a','use_b','consensus'),counts))))
                previous = action
    return rows

def save(name,rows):
    with (ROOT/name).open('w',newline='') as f:
        w = csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def summarize(rows):
    result = []
    for case in CASES:
        for name in POLICIES:
            group = [r for r in rows if r['case']==case and r['policy']==name]
            final = [r for r in group if r['step']==T]
            def total(key,items=group):
                return sum(r[key] for r in items)
            def pct(a,b):
                return round(100*a/b,4) if b else 'NA'
            result.append(dict(case=case,policy=name,
                mean=pct(total('after'),len(group)*B*N),
                final=pct(total('after',final),len(final)*B*N),
                retention=pct(total('retained',final),total('eligible',final)),
                conflict_change=pct(total('conflict_changes'),total('conflicts')),
                **{key:pct(total(key),len(group)*B) for key in ('skip','use_a','use_b','consensus')}))
    return result

if __name__=='__main__':
    with get_context('fork').Pool(5) as pool:
        if '--train' in sys.argv:
            pool.map(train,SEEDS)
        rows = sum(pool.map(evaluate,SEEDS),[])
    save('rounds.csv',rows)
    save('summary.csv',summarize(rows))
