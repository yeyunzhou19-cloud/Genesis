from trial import *
import gzip

assert __debug__
for prefix in ('','holdout-'):
    with gzip.open(ROOT/(prefix+'rounds.csv.gz'),'rt') as f:
        rows=[{k:v if k in ('case','policy') else int(v) for k,v in r.items()}
              for r in csv.DictReader(f)]
    idx={(r['case'],r['policy'],r['seed'],r['step']):r for r in rows}
    assert len(idx)==len(rows)==len(CASES)*len(POLICIES)*len(SEEDS)*T
    with (ROOT/(prefix+'summary.csv')).open() as f:
        assert list(csv.DictReader(f))==[{k:str(v) for k,v in r.items()} for r in summarize(rows)]
    for (c,p,s,t),r in idx.items():
        assert 0<=r['correct']<=N*B
        if p in ('rollback','pause','reverse'):
            assert r['undo']==r['repaired']+r['harmed']
        if t<=LAG:
            assert r['repaired']==r['harmed']==0
        if t<=30 and c not in ('noisy','drift'):
            assert r['correct']==idx['normal',p,s,t]['correct']
        if c=='recovery' and t<=70:
            assert r['correct']==idx['fault',p,s,t]['correct']
        if p in ('audit','tally') and c in ('fault','random','recovery'):
            assert r['correct']==idx['normal',p,s,t]['correct']
        if p=='keep' and c!='drift':
            assert r['correct']==idx[c,p,s,1]['correct']
    print(prefix or 'primary',len(rows),'rows OK')

probes,initial,rounds=data('fault')
plan=torch.ones(B,T,dtype=torch.long)
alarm=monitor(probes,rounds)
mutated=[(*r[:-1],~r[-1]) if t>=50 else r for t,r in enumerate(rounds)]
alt=monitor(probes,mutated)
assert torch.equal(alarm[:,:50+LAG],alt[:,:50+LAG])
assert not torch.equal(alarm,alt)
for p in ('pause','reverse','rollback'):
    a=simulate(plan,alarm,initial,rounds,p)
    b=simulate(plan,alt,initial,mutated,p)
    assert a[:50+LAG]==b[:50+LAG]
store=Store(initial)
ids=rounds[0][1]
old=initial.gather(1,ids)
log=store.promote(store.stage(ids,~old,torch.ones_like(old)))
store.promote(store.stage(ids,old,torch.ones_like(old)))
try:
    apply_audit(store,(ids,~old,log),'rollback')
except ValueError as e:
    assert str(e)=='later revision'
else:
    raise AssertionError('stale rollback accepted')
with (ROOT/(PREFIX+'alarms.csv')).open() as f:
    assert list(csv.DictReader(f))==[{k:str(v) for k,v in r.items()} for r in detection()]
print('PASS',PREFIX,'delayed visibility, conflict refusal and alarm rates')
