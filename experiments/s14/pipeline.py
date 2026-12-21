"""S14: address first, then reversible writes with delayed key and value checks."""
import csv
import sys
from pathlib import Path
from multiprocessing import get_context
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'s10'))
from review_s10 import Store
from transfer import pools, Lookup, torch, SEEDS
torch.set_num_threads(1)
B,N,T,LAG=1024,16,100,3
PREFIX='holdout-' if '--holdout' in sys.argv else ''
CASES=('clean','onebit','near','mixed','drift','shared','late_fault')
# method, initial routing, action on receipt of an audit
SPEC={'oracle':('oracle','undo'),'exact':('exact','undo'),
      'raw':('nearest','off'),'nearest':('nearest','undo'),
      'project':('project','undo'),'guard':('guard','undo'),
      'project_guard':('project_guard','undo'),'short':('guard','latest'),
      'wait':('guard','wait'),'redirect':('guard','redirect')}
row=torch.arange(B)[:,None]

def stream(case):
    g=torch.Generator().manual_seed(240014 if PREFIX else 140014)
    def u(*dims):
        return torch.rand(B,*dims,generator=g)
    # Generate disjoint odd-parity keys. For near pairs choose a common 10-bit
    # prefix and two different suffixes that preserve parity.
    if case=='near':
        prefix=u(1024).topk(N//2+1).indices
        base=(prefix[:,:,None]>>torch.arange(10))&1
        bit=(1-base.sum(-1)%2).unsqueeze(-1)
        first=torch.cat([base,bit,torch.zeros_like(bit)],-1)
        second=first.clone()
        second[:,:,-2:]=1-second[:,:,-2:]
        allkeys=torch.stack([first,second],2).flatten(1,2).float()*2-1
    else:
        allkeys=pools[1][u(2048).topk(N+1).indices]
    keys=allkeys[:,:N]
    y=u(N)<.5
    initial=y^(u(N)>.69)
    events=[]
    for t in range(T):
        change=u(N)<.04
        if case=='drift' and t:
            y=y^change
        target=(u(1)*N).long()
        absent=u(1)<.2
        if case in ('clean','near','onebit'):
            absent.zero_()
        original=allkeys[row,torch.where(absent,N,target)].squeeze(1)
        q=original.clone()
        noise=u(1)
        places=u(12).topk(2).indices
        if case=='near':
            places[:,0]=10
        for j in range(2):
            hit=noise<(.45 if j==0 else .10)
            if case in ('onebit','near','clean'):
                hit.fill_(case!='clean' and j==0)
            q[row,places[:,j:j+1]]*=1-2*hit.float()
        value=torch.where(absent,u(1)<.5,y[row,target])
        bad=case=='late_fault' and t>=30
        live=value^(u(1)>.8)^bad
        audit=value^(u(1)>.8)^bad
        # In shared, a delayed reread repeats the query error.
        check=q if case=='shared' else original
        events.append((y,target,absent,q,live,check,audit))
    return keys,initial,events

def route(keys,q,projection):
    d=(keys!=q[:,None]).sum(-1)
    v,idx=d.topk(2,largest=False)
    pick=idx[:,:1]
    unique=(v[:,:1]<=1)&(v[:,:1]<v[:,1:])
    dist=(projection(keys)-projection(q)[:,None]).square().sum(-1)
    learned=dist.argmin(-1,keepdim=True)
    yes=torch.ones_like(unique)
    return dict(exact=(pick,v[:,:1]==0),nearest=(pick,yes),project=(learned,yes),
                guard=(pick,unique),project_guard=(learned,unique&(pick==learned)))

class Memory:
    def __init__(self,initial,mode):
        self.store=Store(initial)
        self.mode=mode
        self.queue={}
        self.serial=torch.zeros_like(initial,dtype=torch.long)
        self.votes=torch.zeros_like(self.serial)

    def propose(self,t,idx,ok,live):
        loc=row,idx
        self.serial[loc]+=ok.long()
        active=ok&(self.mode not in ('wait','redirect'))
        log=self.store.promote(self.store.stage(idx,live,active))
        self.queue[t+LAG]=(idx,ok,self.serial[loc],log)
        return log[-1]

    def review(self,t,verified,found,report):
        idx,ok,serial,log=self.queue.pop(t)
        zero=torch.zeros_like(ok)
        if self.mode=='off':
            return zero,zero,zero
        if self.mode=='redirect':
            idx,ok=verified,found
            stale=zero
        else:
            stale=ok&(self.serial[row,idx]!=serial)
        same=found&(idx==verified)
        valid=ok&~stale
        revoke=valid&~same&log[-1]
        if self.mode not in ('wait','redirect'):
            assert self.store.rollback(log,revoke.flatten())==int(revoke.sum())
        good=valid&same
        loc=row,idx
        self.votes[loc]+=good.long()*(report.long()*2-1)
        count=self.votes[loc]
        final=report if self.mode=='latest' else torch.where(count==0,report,count>0)
        self.store.promote(self.store.stage(idx,final,good))
        return stale,revoke,good

def val(x):
    return int(x.sum())

@torch.inference_mode()
def run(seed):
    model=Lookup()
    model.load_state_dict(torch.load(ROOT.parent/'s7'/'runs'/f'transfer-{seed}.pt',weights_only=True)[0])
    model.eval()
    rows=[]
    for case in CASES:
        keys,initial,events=stream(case)
        stores={name:Memory(initial,mode) for name,(_,mode) in SPEC.items()}
        for t,(truth,target,absent,q,live,_,_) in enumerate(events):
            options=route(keys,q,model.proj)
            options['oracle']=target,~absent
            if t>=LAG:
                _,old_target,old_absent,_,_,check,report=events[t-LAG]
                match=(keys==check[:,None]).all(-1)
                verified=match.long().argmax(1,keepdim=True)
                found=match.any(1,keepdim=True)
            for name,(routing,mode) in SPEC.items():
                mem=stores[name]
                stale=undo=audited=bad_audit=wrong_undo=0
                if t>=LAG:
                    prior=mem.queue[t][0]
                    s,r,a=mem.review(t,verified,found,report)
                    stale,undo,audited=map(val,(s,r,a))
                    wrong_undo=val(r&(old_absent|(prior!=old_target)))
                    bad_audit=val(a&(old_absent|(verified!=old_target)))
                idx,ok=options[routing]
                wrong=absent|(idx!=target)
                hit=ok&~wrong
                answer=mem.store.value[row,idx]
                read=val(hit&(answer==truth[row,target]))
                changed=mem.propose(t,idx,ok,live)
                correct=mem.store.value==truth
                rows.append(dict(seed=seed,case=case,policy=name,step=t+1,present=val(~absent),
                    accepted=val(ok),hit=val(hit),read=read,missing_accepted=val(ok&absent),
                    writes=val(changed),miswrite=val(changed&wrong),
                    stale=stale,undo=undo,wrong_undo=wrong_undo,audited=audited,
                    bad_audit=bad_audit,correct=val(correct),perfect=val(correct.all(1))))
    return rows

def save(name,rows):
    with (ROOT/(PREFIX+name+'.csv')).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def summary(rows):
    out=[]
    for case in CASES:
        for name in SPEC:
            group=[r for r in rows if r['case']==case and r['policy']==name]
            def total(k):
                return sum(r[k] for r in group)
            def pct(n,d):
                return round(100*n/d,4) if d else 'NA'
            n=B*len(group)
            eligible=sum(r['miswrite'] for r in group if r['step']<=T-LAG)
            out.append(dict(case=case,policy=name,coverage=pct(total('accepted'),n),
                address=pct(total('hit'),total('present')),read=pct(total('read'),total('present')),
                missing_accept=pct(total('missing_accepted'),n-total('present')),
                miswrite=pct(total('miswrite'),n),reversed=pct(total('wrong_undo'),eligible),
                stale=pct(total('stale'),B*(T-LAG)*len(SEEDS)),bad_audit=total('bad_audit'),
                accuracy=pct(total('correct'),n*N),perfect=pct(total('perfect'),n)))
    return out

if __name__=='__main__':
    with get_context('fork').Pool(5) as pool:
        rows=sum(pool.map(run,SEEDS),[])
    save('rounds',rows)
    save('summary',summary(rows))
