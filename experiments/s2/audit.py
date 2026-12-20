"""Cross-check the S2 records without re-running a forward pass."""
import csv, json, hashlib
from pathlib import Path
from statistics import mean
import torch
from run import data, JOBS, OUT

x,y=data()
ids=((x>0).long() @ (2**torch.arange(16)))
assert ids.sort().values.equal(torch.arange(65536))
assert (y[2048:4096,-1].unique().numel()==2)
for seed in (42,43,44):
    rng=torch.Generator().manual_seed(seed+800)
    h=hashlib.sha256()
    prefixes={}
    for step in range(1,1001):
        idx=torch.randint(4096,len(ids),(64,),generator=rng)
        h.update(idx.numpy().tobytes())
        prefixes[step]=h.hexdigest()
    for kind,s,t in JOBS:
        if s!=seed:
            continue
        log=OUT/f'{kind}-{s}-{t}.jsonl'
        for line in log.read_text().splitlines():
            r=json.loads(line)
            assert r['samples']==prefixes[r['step']]
print("PASS: 65536 unique inputs, disjoint S2 partitions and paired training streams")

def read(name):
    with open(name) as f:
        return [{k:(v if k=='kind' else float(v) if k.endswith('_pct') else int(v))
                 for k,v in row.items()} for row in csv.DictReader(f)]

rows=read('scores.csv')
expected={(k,s,t,u,r) for k,s,t in JOBS for u in {1000,8000//t} for r in (8,16,32)}
assert len(rows)==len(expected)==90
for row in rows:
    expected.remove(tuple(row[key] for key in ('kind','seed','train_ticks','updates','read_tick')))
    assert row['params']=={'ctm':27358,'lstm':34880}[row['kind']]
    assert row['budget']==row['train_ticks']*row['updates'] and row['n']==2048
    assert 0<=row['exact']*4<=row['last4']<=8192
    assert row['exact']*12<=row['correct']-row['last4']<=24576
summary=read('summary.csv')
assert len(summary)==len({(r['kind'],r['ticks'],r['updates']) for r in summary})==10
for s in summary:
    g=[r for r in rows if r['kind']==s['kind'] and r['updates']==s['updates']
       and r['train_ticks']==r['read_tick']==s['ticks']]
    assert len(g)==3 and all(s['exact_'+str(r['seed'])]==r['exact'] for r in g)
    assert s['budget']==s['ticks']*s['updates']
    for key,out,width in [('correct','position',16),('last4','last4',4),('exact','exact',1)]:
        assert abs(mean(r[key] for r in g)*100/(2048*width)-s[out+'_pct'])<=0.00005001
print("PASS: 18 runs, 30 endpoints, 90 readouts, 10 summary rows")
