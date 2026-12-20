"""Frozen S11 controller, delayed audits and S10 versioned rollback."""
import csv
import sys
from pathlib import Path
from multiprocessing import get_context
ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'s11'))
from meta import torch, Store, Controller, stream, update, SEEDS, N

B,T,LAG = 1024,100,3
CASES = ('normal','fault','recovery','noisy','joint','drift','random')
POLICIES = ('keep','s11','matched','rollback','pause','reverse','audit','tally')
OFFSET = 1000000 if '--holdout' in sys.argv else 0
PREFIX = 'holdout-' if OFFSET else ''

def data(case):
    g = torch.Generator().manual_seed(120350+OFFSET)
    probes,p = stream(g,B,T,'binary')
    def u(*shape):
        return torch.rand(*shape,generator=g)
    truth = u(B,N)<.5
    initial = truth^(u(B,N)>=.69)
    order = u(B,N).argsort(1)
    out = []
    for t in range(T):
        flip = case!='normal' and t>=30 and (case!='recovery' or t<70)
        change = u(B,N)<.04
        if case=='drift' and t:
            truth = truth^change
        def addresses(k):
            return order[:,(k*t+torch.arange(k))%N]
        idx,full = addresses(2),addresses(3)
        a,b = [truth^(u(B,N)>=(.5 if flip and case=='random' else p[:,t,i,None]))^(flip and case!='random') for i in range(2)]
        audit = truth^(u(B,N)>=(.6 if case=='noisy' else .8))^(flip and case=='joint')
        out.append((truth,idx,full,a,b,audit.gather(1,idx)))
    return probes,initial,out

def monitor(probes,rounds):
    # Each arriving audit compares two independent records per source against
    # that source's control. A positive product means the two signals agree.
    scores = torch.zeros(B,T)
    for t in range(LAG,T):
        k = t-LAG
        _,idx,_,a,b,report = rounds[k]
        agree = torch.stack([src.gather(1,idx)==report for src in (a,b)],2)
        scores[:,t] = ((2*agree.float()-1)*(2*probes[:,k,None,:]-1)).sum((1,2))
    prefix = torch.cat([torch.zeros(B,1),scores.cumsum(1)],1)
    end = torch.arange(1,T+1)
    net = prefix[:,end]-prefix[:,(end-8).clamp_min(0)]
    return (net<=-4)&(end>=LAG+8)

def apply_audit(store,previous,policy):
    idx,report,log = previous
    if policy in ('audit','tally'):
        accept = torch.ones_like(report)
        if policy=='tally':
            loc = torch.arange(B)[:,None],idx
            store.tally[loc] += report.long()*2-1
            accept = store.tally[loc]!=0
            report = store.tally[loc]>0
        store.promote(store.stage(idx,report,accept))
        return 0
    loc,version,old,changed = log
    rollback_mask = changed & (store.value[loc]!=report)
    return store.rollback((loc,version,old,rollback_mask),torch.ones(B,dtype=torch.bool))

def simulate(plan,alarm,initial,rounds,policy):
    store = Store(initial)
    pending = {}
    rows = []
    for t,(truth,idx,full,a,b,report) in enumerate(rounds):
        count = repaired = harmed = 0
        if t in pending:
            before = store.value==truth
            count = apply_audit(store,pending.pop(t),policy)
            after = store.value==truth
            repaired = int((after&~before).sum())
            harmed = int((~after&before).sum())
        if policy in ('audit','tally'):
            pending[t+LAG] = idx,report,None
        elif policy!='keep':
            if policy=='s11':
                idx = full
            action = plan[:,t].clone()
            if policy=='pause':
                action[alarm[:,t]] = 0
            x,y = a.gather(1,idx),b.gather(1,idx)
            if policy=='reverse':
                x,y = x^alarm[:,t,None],y^alarm[:,t,None]
            log = update(store,action,idx,x,y)
            if policy in ('rollback','pause','reverse'):
                pending[t+LAG] = idx,report,log
        rows.append((int((store.value==truth).sum()),count,repaired,harmed))
    return rows

@torch.inference_mode()
def run(seed):
    model = Controller()
    model.load_state_dict(torch.load(ROOT.parent/'s11'/'runs'/f'gru-{seed}.pt',weights_only=True))
    model.eval()
    rows = []
    for case in CASES:
        probes,initial,rounds = data(case)
        plan = model(probes).argmax(-1)
        alarm = monitor(probes,rounds)
        for policy in POLICIES:
            results = simulate(plan,alarm,initial,rounds,policy)
            for t,(correct,count,fixed,damaged) in enumerate(results):
                rows.append(dict(seed=seed,case=case,policy=policy,step=t+1,
                    correct=correct,undo=count,repaired=fixed,harmed=damaged))
    return rows

def save(name,rows):
    with (ROOT/(PREFIX+name+'.csv')).open('w',newline='') as f:
        w = csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def summarize(raw):
    result = []
    for case in CASES:
        for policy in POLICIES:
            group = [r for r in raw if r['case']==case and r['policy']==policy]
            def accuracy(lo,hi):
                hits = sum(r['correct'] for r in group if lo<=r['step']<=hi)
                return round(hits*100/(len(SEEDS)*B*N*(hi-lo+1)),4)
            result.append(dict(case=case,policy=policy,r30=accuracy(30,30),r70=accuracy(70,70),
                  r100=accuracy(100,100),mean=accuracy(1,100),last20=accuracy(81,100),
                  **{k:sum(r[k] for r in group) for k in ('undo','repaired','harmed')}))
    return result

def detection():
    rows = []
    for case in CASES:
        probes,_,rounds = data(case)
        alarm = monitor(probes,rounds)
        hit = alarm[:,33:70]
        seen = hit.any(1)
        delay = hit.int().argmax(1)[seen]+3
        rows.append(dict(case=case,pre=float(alarm[:,10:30].float().mean()*100),
             during=float(alarm[:,30:70].float().mean()*100),
             last20=float(alarm[:,80:].float().mean()*100),
             any34_70=int(seen.sum()),median_if_seen=int(delay.median()) if seen.any() else 'NA'))
    return rows

if __name__=='__main__':
    with get_context('fork').Pool(5) as pool:
        rows = sum(pool.map(run,SEEDS),[])
    save('rounds',rows)
    save('summary',summarize(rows))
    save('alarms',detection())
