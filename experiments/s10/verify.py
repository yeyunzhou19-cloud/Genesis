import sys
PREFIX = 'holdout-' if '--holdout' in sys.argv else ''
from review_s10 import Store, torch, step, N, csv, PLANS, B, CASES, SEEDS, R

def conflict(f):
    try:
        f()
    except ValueError:
        return
    raise AssertionError('stale version accepted')

assert __debug__
x = torch.zeros(2,N,dtype=torch.bool)
q = torch.arange(N).expand(2,-1)
yes = torch.ones(2,8,dtype=torch.bool)
a = torch.ones(2,8,N,dtype=torch.bool)
s = Store(x)
idx = q[:,:1]
candidate = s.stage(idx,~x[:,:1],yes[:,:1])
assert torch.equal(s.value,x)
log = s.promote(candidate)
for val in [False,True]:
    s.promote(s.stage(idx,torch.full_like(idx,val,dtype=torch.bool),yes[:,:1]))
conflict(lambda:s.rollback(log,yes[:,0]))
conflict(lambda:s.promote(candidate))
assert (s.version[:,0]==3).all()
s = Store(x)
step(s,'paired4',q,0,a,~a,yes)
assert s.version.sum()==0
c = yes.clone()
c[0,3] = False
_, w, r, calls = step(s,'post6',q,0,a,a,c)
assert (w,r,calls)==(12,3,8)
assert not s.value[0,:3].any() and s.value[0,3:6].all() and s.value[1,:6].all()
s = Store(x)
step(s,'adaptive6',q,0,a,a,~yes)
for t in range(3):
    step(s,'adaptive6',q,6,a,a,yes)
    assert bool(s.value.any()) == (t>=1)
with open(PREFIX+'rounds.csv') as f:
    rows = [{k:v if k in ('case','policy') else int(v) for k,v in row.items()}
            for row in csv.DictReader(f)]
with open(PREFIX+'summary.csv') as f:
    totals = list(csv.DictReader(f))
assert len(totals)==len(PLANS)*len(CASES)
assert len(rows)==len(totals)*len(SEEDS)*R
for row in rows:
    assert row['after']-row['before']==row['fixed']-row['damaged']
    assert row['writes']-row['undone']==row['fixed']+row['damaged']
    assert row['calls']==(0 if row['policy']=='keep' else B*8)
for case in CASES:
    for p in PLANS:
        key = lambda row: row['case']==case and row['policy']==p
        group = list(filter(key,rows))
        total, = filter(key,totals)
        assert {(r['round'],r['seed']) for r in group}=={(t,s) for t in range(1,R+1) for s in SEEDS}
        for k in ('fixed','damaged','writes','undone','calls'):
            assert int(total[k])==sum(r[k] for r in group)
        for t in (1,4,8,12):
            correct = sum(r['after'] for r in group if r['round']==t)
            assert float(total['r'+str(t)])==round(correct*100/(len(SEEDS)*B*N),4)
print('PASS: staging, ABA conflicts, disagreement, selective undo, freeze/reopen,',len(rows),'round rows and',len(totals),'summaries')
