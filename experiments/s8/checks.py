from aggregate_s8 import read,group,output,pct,mean
data=read('pair',60)
pairs=[]
for key,rs in group(data,['lag','method']):
    pairs.append(dict(**key,pre=pct(mean(int(r['pre']) for r in rs)/8192),
                       post=pct(mean(int(r['post']) for r in rs)/32768)))
output('pair-summary',pairs)
from collections import defaultdict
changes=defaultdict(list)
for row in read('repairs',300):
    changes[row['keys'],row['lag'],row['method']].append(row)
summary=[]
for (n,lag,method),g in changes.items():
    assert len(g)==10
    summary.append(dict(keys=n,lag=lag,method=method,**{k:pct(mean(int(r[k]) for r in g)/1024) for k in ('before','after','fixed','broken')}))
output('repair-summary',summary)
print('PASS: paired task and pooled correction')
