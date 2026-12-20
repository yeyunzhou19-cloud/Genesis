import gzip
import csv
from meta import ROOT, B, N, T, CASES, SEEDS, POLICIES, summarize, Controller, torch

def read(name):
    with (ROOT/name).open() as f:
        return list(csv.DictReader(f))

assert __debug__
with gzip.open(ROOT/'rounds.csv.gz','rt') as f:
    rows = [{k:v if k in ('case','policy') else int(v) for k,v in r.items()}
            for r in csv.DictReader(f)]
assert len(rows)==len(SEEDS)*len(CASES)*T*len(POLICIES)
keys = {}
for r in rows:
    k = r['case'],r['policy'],r['seed'],r['step']
    assert k not in keys
    keys[k]=r
    assert sum(r[a] for a in ('skip','use_a','use_b','consensus'))==B
    assert r['after']-r['before']==r['fixed']-r['damaged']
    assert 0<=r['fixed']+r['damaged']<=3*(B-r['skip'])
    assert 0<=r['conflict_changes']<=r['conflicts']<=3*B
    assert r['retained']<=r['eligible']<=B*N
    if r['policy'] in ('keep','agree'):
        assert r['conflict_changes']==0
    if r['case']=='copy':
        assert r['conflicts']==0
    if r['case']!='drift' and r['step']>1:
        assert keys[(*k[:3],r['step']-1)]['after']==r['before']
for c in CASES:
    for s in SEEDS:
        for p in ('shuffle','reset'):
            assert keys[c,p,s,1]['after']==keys[c,'meta',s,1]['after']
summary = read('summary.csv')
assert [{k:str(v) for k,v in row.items()} for row in summarize(rows)]==summary
ends = read('endpoints.csv')
paired = read('paired.csv')
assert len(ends)==360 and len(paired)==72
for r in paired:
    matches = [z for z in ends if all(z[k]==r[k] for k in ('case','hops','policy'))]
    assert {int(z['seed']) for z in matches}==set(SEEDS) and len(matches)==5
    assert abs(sum(float(z['accuracy']) for z in matches)/5-float(r['accuracy']))<.000051
    for z in matches:
        c,p,s = z['case'],z['policy'],int(z['seed'])
        if c!='graph':
            assert abs(float(z['accuracy'])-keys[c,p,s,T]['after']*100/(B*N))<.000001
for s in SEEDS:
    m = Controller()
    m.load_state_dict(torch.load(ROOT/'runs'/f'gru-{s}.pt',weights_only=True))
print('PASS',len(rows),'round rows,',len(ends),'endpoints,',sum(q.numel() for q in m.parameters()),'parameters')
