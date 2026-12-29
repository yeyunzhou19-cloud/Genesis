"""Group averages in percent, paired three-layer minus two-layer in points."""
import json
import statistics
import sys

with open(sys.argv[1] if len(sys.argv)>1 else 'results.json') as f:
    runs = json.load(f)['runs']


def means(items):
    return ' '.join(f'{100*statistics.mean(r[k] for r in items):6.2f}'
                    for k in ('old','new','balanced'))


print('base old/new/average',means([r['base'] for r in runs]))
print('replay depth steps MACs old new balanced')
groups = {}
for rows in zip(*(r['arms'] for r in runs),strict=True):
    keys = {(r['replay'],r['depth'],r['steps'],r['macs']) for r in rows}
    if len(keys)!=1:
        raise ValueError('misaligned rows')
    key = keys.pop()
    print(*key,means(rows))
    groups[key[:3]] = rows
for rate in sorted({key[0] for key in groups}):
    child = groups[rate,3,400]
    for k,parent in groups.items():
        if k[:2] == (rate,2):
            diff = [100*(a['balanced']-b['balanced']) for a,b in zip(child,parent)]
            print(f'{rate:.1%} vs {k[2]}: {statistics.mean(diff):+.2f} pp',
                  [round(d,2) for d in diff])
