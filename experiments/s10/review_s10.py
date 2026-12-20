"""S10. Frozen ranking, paired counterfactuals and versioned local rollback."""
import csv
import sys
OFFSET = 1000000 if "--holdout" in sys.argv else 0
PREFIX = "holdout-" if OFFSET else ""
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 's9'))
from study import torch, generate, table, rank, load, SEEDS, N, mp

B, R = 1024, 12
CASES = ('clean','late','random','shared','recovery','drift')
# Each group ends with a primary control if marked !. P = primary,
# V = independent verifier, D = both (two calls per record).
PLANS = {'keep': [], 'direct8': [('P',8)], 'front6': [('P',6)],
         'adaptive6': [('P!',3),('P!',3)],
         'post6': [('P!',3),('P!',3)], 'verify8': [('V',8)],
         'paired4': [('D',4)], 'paired3': [('D!',2),('D!',1)],
         'jitter6': [], 'tally8': [('P',8)]}

class Store:
    def __init__(self, x):
        self.value = x.clone()
        self.recent = torch.ones((len(x),4),dtype=torch.bool)
        self.tally = torch.zeros_like(x,dtype=torch.long)
        self.version = torch.zeros_like(x, dtype=torch.long)

    def stage(self, idx, proposal, accept):
        loc = torch.arange(len(idx))[:,None], idx
        return loc, self.version[loc], self.value[loc], proposal, accept

    def promote(self, pending):
        loc, version, old, new, accept = pending
        changed = accept & (new != old)
        if ((self.version[loc] != version) & changed).any():
            raise ValueError('stale candidate')
        self.value[loc] = torch.where(changed, new, self.value[loc])
        self.version[loc] += changed.long()
        return loc, self.version[loc], old, changed

    def rollback(self, log, rejected):
        loc, version, old, changed = log
        mask = changed & rejected[:,None]
        if ((self.version[loc] != version) & mask).any():
            raise ValueError('later revision')
        self.value[loc] = torch.where(mask, old, self.value[loc])
        self.version[loc] += mask.long()
        return int(mask.sum())

def step(store, policy, order, cursor, primary, verifier, controls, split=3):
    slot = writes = undone = 0
    allowed = torch.ones(len(order), dtype=torch.bool)
    if policy == "adaptive6":
        allowed = store.recent.sum(1) >= 3
    if policy == 'front6':
        allowed = controls[:,:2].all(1)
        slot = 2
    plan = PLANS[policy]
    if policy == 'jitter6':
        assert 1 <= split <= 5
        plan = [('P!',split), ('P!',6-split)]
    for kind, count in plan:
        idx = order[:,(cursor + torch.arange(count)) % N]
        cursor += count
        paired = kind[0] == 'D'
        slots = slot + torch.arange(count) * (2 if paired else 1)
        at = torch.arange(len(order))[:,None], idx
        source = verifier if kind[0] == 'V' else primary
        proposal = source[at[0],slots,at[1]]
        accept = allowed[:,None].expand_as(idx)
        if policy == 'tally8':
            store.tally[at] += proposal.long()*2-1
            accept = store.tally[at] != 0
            proposal = store.tally[at] > 0
        if paired:
            accept = accept & (proposal == verifier[at[0],slots+1,at[1]])
        pending = store.stage(idx, proposal, accept)
        log = store.promote(pending)
        writes += int(log[-1].sum())
        slot += count * (2 if paired else 1)
        if kind.endswith('!'):
            undone += store.rollback(log, ~controls[:,slot])
            if policy == "adaptive6":
                store.recent = torch.cat([store.recent[:,1:],controls[:,slot,None]],1)
                allowed = store.recent.sum(1) >= 3
            slot += 1
    assert slot == (0 if policy == 'keep' else 8)
    return cursor % N, writes, undone, slot

def scenario(case, t, truth):
    g = torch.Generator().manual_seed(702100+OFFSET+t)
    def u(*dims):
        return torch.rand((B,*dims),generator=g)
    onset = (u(1)*9).long()
    if case != 'random':
        onset.fill_({'late':2,'shared':2,'recovery':0 if 4<=t<8 else 8}.get(case,8))
    bad = torch.arange(8) >= onset
    if case == 'drift' and t:
        truth = truth ^ (u(N)<.04)
    # Three independent source votes, majority correct with probability .902.
    def majority(shape):
        return (u(*shape,3)<torch.tensor([.9,.8,.7])).sum(-1)>=2
    controls = majority((8,)) ^ bad
    a = majority((N,))
    b = majority((N,))
    # Share the same per-record draws across time slots within a round.
    primary = (truth ^ ~a)[:,None,:] ^ bad[:,:,None]
    verifier = (truth ^ ~b)[:,None,:] ^ (bad[:,:,None] & (case=='shared'))
    return truth, primary, verifier, controls

@torch.inference_mode()
def run(seed):
    st, _, target = generate(702001+OFFSET,B,'standard',table(seed))
    order = rank(st,load(seed)[0],'learned',N)
    splits = torch.randint(1,6,(R,),generator=torch.Generator().manual_seed(804012+OFFSET)).tolist()
    rows = []
    for case in CASES:
        truth = target.current
        stores = {p:Store(st.answer) for p in PLANS}
        cursors = dict.fromkeys(PLANS,0)
        for t in range(R):
            truth, a, b, c = scenario(case,t,truth)
            for p, store in stores.items():
                old = store.value == truth
                cursors[p], w, r, calls = step(store,p,order,cursors[p],a,b,c,splits[t])
                new = store.value == truth
                fixed, damaged = int((~old & new).sum()), int((old & ~new).sum())
                assert fixed+damaged == w-r
                rows.append(dict(seed=seed,case=case,policy=p,round=t+1,n=B*N,
                    before=int(old.sum()),after=int(new.sum()),fixed=fixed,
                    damaged=damaged,writes=w,undone=r,calls=B*calls))
    return rows

def save(name, rows):
    with open(PREFIX+name+'.csv','w',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)

if __name__ == '__main__':
    torch.set_num_threads(1)
    with mp.get_context('fork').Pool(5) as pool:
        raw = sum(pool.map(run, SEEDS),[])
    save('rounds',raw)
    summary = []
    for case in CASES:
        for p in PLANS:
            group = [x for x in raw if x['case']==case and x['policy']==p]
            def acc(t):
                return round(sum(x['after'] for x in group if x['round']==t)*100/(len(SEEDS)*B*N),4)
            summary.append(dict(case=case,policy=p,r1=acc(1),r4=acc(4),r8=acc(8),r12=acc(12),
                **{k:sum(x[k] for x in group) for k in ('fixed','damaged','writes','undone','calls')}))
    save('summary',summary)
