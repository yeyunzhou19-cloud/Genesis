"""Compute averages across five seeds using raw counts, plus seed ranges."""
import csv,json
from pathlib import Path
from statistics import mean
from collections import defaultdict

def read(filename):
    with open(filename) as f:
        return [{k:int(v) if v.isdigit() else v for k,v in r.items()} for r in csv.DictReader(f)]

def group(rows,keys):
    groups=defaultdict(list)
    for r in rows:
        groups[tuple(r[k] for k in keys)].append(r)
    for key,items in groups.items():
        assert sorted(r['seed'] for r in items)==list(range(42,47))
        yield key,items

def write(name,rows):
    with open(name,'w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def rates(items,divisors):
    return {k+'_pct':round(100*mean(r[k] for r in items)/n,4) for k,n in divisors.items()}

lengths=read('lengths.csv')
assert len(lengths)==75
for _,g in group(lengths,['kind','length']):
    assert all(r['n']==1024 and r['exact']*r['length']<=r['correct']<=1024*r['length'] for r in g)
for k in ('wide','cmm','off'):
    for s in range(42,47):
        g=sorted((r for r in lengths if r['kind']==k and r['seed']==s),key=lambda r:r['length'])
        assert [r['length'] for r in g]==[16,64,128,256,512]
        assert all(a['exact']>=b['exact'] for a,b in zip(g,g[1:]))
samples={}
for k in ('wide','cmm','off'):
    for s in range(42,47):
        root=Path('../s3') if k!='wide' and s<45 else Path('.')
        logs=[json.loads(x) for x in (root/f'runs/stream-{k}-{s}.jsonl').read_text().splitlines()]
        assert logs[-1]['step']==1000 and samples.setdefault(s,logs[-1]['samples'])==logs[-1]['samples']
summary=[]
for (k,n),g in group(lengths,['kind','length']):
    scores=[100*r['exact']/1024 for r in g]
    summary.append(dict(kind=k,length=n,params=g[0]['params'],
         **rates(g,dict(exact=1024,correct=n*1024,tail16=16384)),minimum=round(min(scores),4),maximum=round(max(scores),4)))
write('length-summary.csv',summary)
memory=read('memory.csv')
assert len(memory)==135
summary=[]
for (k,o,t,d),g in group(memory,['kind','order','updates','delay']):
    summary.append(dict(kind=k,order=o,updates=t,delay=d,params=g[0]['params'],
          **rates(g,dict(copy_exact=128,copy_bits=512,query=512,balanced=192,all_keys=128))))
write('memory-summary.csv',summary)
print('Verified sample streams, seed coverage and nested exact scores.')
