"""S13: choose recent vs cumulative evidence without reading test labels."""
import csv
import sys
from pathlib import Path
from multiprocessing import get_context
ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'s12'))
import trial
from trial import B,T,N,LAG,SEEDS,torch,monitor
from torch import nn

torch.set_num_threads(1)
if '--fresh' in sys.argv:
    trial.OFFSET = 2000000
    trial.PREFIX = 'fresh-'
CASES = ('stable','source','world','both','mixed','slow','noisy','joint')
RULES = ('latest','tally','recent3','bayes','threshold','learned','local','decay','tie_latest','reset')
H = 16
Q = (1-.92**H)/2

def gate():
    return nn.Sequential(nn.Linear(5,16),nn.SiLU(),nn.Linear(16,1))

def features(n,total,last,flips,rate):
    return torch.stack([n/7,total*last/n,flips/(n-1).clamp_min(1),
                        (total.abs()<=1).float(),rate.expand_as(last)],-1)

def train(seed):
    torch.manual_seed(seed)
    model = gate()
    opt = torch.optim.AdamW(model.parameters(),lr=.008)
    losses = []
    for i in range(500):
        # Synthetic histories: each bank contains zero, half or all volatile keys.
        b = 128
        moving = torch.rand(b,N)<(torch.randint(3,(b,1))/2)
        length = torch.randint(2,8,(b,1))
        truth = torch.randint(2,(b,N)).bool()
        total = torch.zeros(b,N)
        flips = total.clone()
        last = total.clone()
        for k in range(7):
            live = length>k
            if k:
                truth ^= live & moving & (torch.rand(b,N)<Q)
            vote = 2*(truth^(torch.rand(b,N)<.2)).float()-1
            if k:
                flips += live & (vote!=last)
            last = torch.where(live,vote,last)
            total += live*vote
        rate = flips.mean(1,keepdim=True)/(length-1)
        x = features(length.expand_as(total),total,last,flips,rate)
        # Only supervise decisions where the two non-tied options disagree.
        mask = total*last<0
        target = ((last>0)==truth).float()
        loss = nn.functional.binary_cross_entropy_with_logits(model(x[mask]).flatten(),target[mask])
        opt.zero_grad()
        loss.backward()
        opt.step()
        if i in (0,99,299,499):
            losses.append(loss.item())
    torch.save(model.state_dict(),ROOT/'runs'/f'gate-{seed}.pt')
    return losses

def dataset(case):
    base = {'stable':'normal','source':'fault','both':'drift','joint':'joint','noisy':'noisy'}.get(case,'normal')
    probes,initial,rounds = trial.data(base)
    if case in ('world','mixed','slow'):
        # Reproduce S12 drift with identical draws and toggle source inversion separately.
        _,_,drift = trial.data('drift')
        g = torch.Generator().manual_seed(13201+trial.OFFSET)
        change = torch.zeros_like(initial)
        for t,(y,idx,full,a,b,z) in enumerate(rounds):
            if case=='slow':
                if t:
                    change ^= torch.rand(y.shape,generator=g)<.01
            else:
                change = y^drift[t][0]
                if case=='mixed':
                    change[:,N//2:] = False
            rounds[t]=(y^change,idx,full,a^change,b^change,z^change.gather(1,idx))
    return probes,initial,rounds

class Evidence:
    def __init__(self,initial):
        self.pred = {p:initial.clone() for p in RULES}
        self.n,self.total,self.last,self.flips = [torch.zeros_like(initial,dtype=torch.float) for _ in range(4)]
        self.prev = self.last.clone()
        self.decay = self.last.clone()
        self.reset = self.last.clone()
        # Joint mass per regime and latent bit at the last sampled time.
        self.mass = torch.full((*initial.shape,2,2),.25)

    def accept(self,idx,z,model):
        loc = torch.arange(B)[:,None],idx
        old = self.last[loc]
        vote = z.float()*2-1
        self.flips[loc] += (old!=0)&(vote!=old)
        self.n[loc] += 1
        self.total[loc] += vote
        counts = (self.n-1).clamp_min(0).sum(1,keepdim=True)
        rate = self.flips.sum(1,keepdim=True)/counts.clamp_min(1)
        total = self.total[loc]
        tally = torch.where(total==0,self.pred['tally'][loc],total>0)
        self.pred['latest'][loc] = z
        self.pred['tally'][loc] = tally
        recent = vote+old+self.prev[loc]
        self.pred['recent3'][loc] = torch.where(recent==0,self.pred['recent3'][loc],recent>0)
        self.decay[loc] = .75*self.decay[loc]+vote
        self.pred['decay'][loc] = self.decay[loc]>0
        self.pred['tie_latest'][loc] = torch.where(total==0,z,tally)
        # After two consecutive contradictions, replace that key's running sum.
        s = self.reset[loc]
        self.reset[loc] = torch.where((old==vote)&(s*vote<0),2*vote,s+vote)
        self.pred['reset'][loc] = torch.where(self.reset[loc]==0,self.pred['reset'][loc],self.reset[loc]>0)
        self.prev[loc],self.last[loc] = old,vote
        x = features(self.n[loc],total,vote,self.flips[loc],rate)
        self.pred['threshold'][loc] = torch.where(rate>.39,z,tally)
        for p in ('learned','local'):
            if p=='local':
                x[...,4] = .39
            pick = model(x).squeeze(-1)>0
            self.pred[p][loc] = torch.where((total==0)|pick,z,tally)
        m = self.mass[loc]
        m[:,:,1] = (1-Q)*m[:,:,1]+Q*m[:,:,1].flip(-1)
        obs = torch.stack([~z,z],-1).float()
        m *= .2+.6*obs.unsqueeze(2)
        m /= m.sum((2,3),keepdim=True)
        self.mass[loc] = m
        self.pred['bayes'][loc] = m[:,:,:,1].sum(-1)>.5
        return rate>.39

@torch.inference_mode()
def evaluate(seed):
    model = gate()
    model.load_state_dict(torch.load(ROOT/'runs'/f'gate-{seed}.pt',weights_only=True))
    model.eval()
    rows = []
    for case in CASES:
        probes,initial,rounds = dataset(case)
        source = monitor(probes,rounds)
        memory = Evidence(initial)
        moving = torch.zeros(B,1,dtype=torch.bool)
        for t,(y,*_) in enumerate(rounds):
            if t>=LAG:
                _,idx,_,_,_,z = rounds[t-LAG]
                moving = memory.accept(idx,z,model)
            row = dict(seed=seed,case=case,step=t+1,source=int(source[:,t].sum()),
                       world=int(moving.sum()),both=int((source[:,t,None]&moving).sum()))
            for p,pred in memory.pred.items():
                correct = pred==y
                row[p] = int(correct.sum())
                if case=='mixed':
                    row[p+'_moving'] = int(correct[:,:N//2].sum())
            rows.append(row)
    return rows

def save(name,rows):
    with (ROOT/(name+'.csv')).open('w',newline='') as f:
        w = csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def summarize(rows):
    results = []
    for case in CASES:
        group = [r for r in rows if r['case']==case and r['step']>80]
        def pct(k,n):
            return round(sum(r[k] for r in group)*100/(len(group)*n),4)
        result = dict(case=case,**{k:pct(k,B) for k in ('source','world','both')})
        result.update({p:pct(p,B*N) for p in RULES})
        results.append(result)
        if case=='mixed':
            moving = {p:pct(p+'_moving',B*N//2) for p in RULES}
            results.append(dict(case='moving_half',**moving))
            results.append(dict(case='static_half',**{p:round(sum(r[p]-r[p+'_moving'] for r in group)*100/(len(group)*B*N//2),4) for p in RULES}))
    return results

if __name__=='__main__':
    with get_context('fork').Pool(5) as pool:
        if '--train' in sys.argv:
            losses = pool.map(train,SEEDS)
            save('loss',[dict(seed=s,step=i,loss=v) for s,l in zip(SEEDS,losses)
                         for i,v in zip((1,100,300,500),l)])
        rows = sum(pool.map(evaluate,SEEDS),[])
    save(trial.PREFIX+'rounds',rows)
    save(trial.PREFIX+'summary',summarize(rows))
