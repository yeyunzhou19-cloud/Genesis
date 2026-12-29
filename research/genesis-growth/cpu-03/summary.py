"""Report percent scores and paired percentage point differences."""
import json
import statistics
import sys

with open(sys.argv[1] if len(sys.argv)>1 else 'results.json') as f:
    runs = json.load(f)['runs']
groups = {}
for r in runs:
    for a in r['arms']:
        groups.setdefault((a['depth'],a['steps']),[]).append(a)
fields = ('old','new','balanced')
for split in ('validation','test'):
    print(split,'depth steps MACs old new balanced')
    for k,rows in groups.items():
        if split in rows[0]:
            print(*k,rows[0]['macs'],*(f'{100*statistics.mean(r[split][s] for r in rows):.2f}'
                                        for s in fields))
child = groups[3,1000]
for k,rows in groups.items():
    if k[0]==2 and 'test' in rows[0]:
        for s in fields:
            d = [100*(a['test'][s]-b['test'][s]) for a,b in zip(child,rows,strict=True)]
            print('3L minus 2L',k[1],s,round(statistics.mean(d),3),[round(x,2) for x in d])
