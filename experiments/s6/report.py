"""Recalculate every aggregate from per-seed counts."""
from collections import defaultdict
from statistics import mean
from pathlib import Path
import csv,json
def log(arm,s):
    return json.loads(Path(f'runs/{arm}-{s}.json').read_text())

arms=('joint4','joint8','core','slots4','slots8')
policies=('none','fixed','auto')
seeds=range(42,47)
for s in seeds:
    assert len({log(k,s)[-1][2] for k in arms})==1
    assert len({log(k,s)['stream'] for k in policies})==1
    for k in policies:
        trace=log(k,s)['trace']
        assert len(trace)==20 and all(r==int(k=='fixed' or (k=='auto' and ok<61)) for _,ok,r in trace)
with open('scores.csv') as f:
    rows=list(csv.DictReader(f))
assert len(rows)==305
groups=defaultdict(list)
for r in rows:
    k=r['scenario']
    k='update' if k.startswith('update') else k
    key=(r['arm'],r['keys'],k,r['task'],r['removed'])
    assert int(r['nq'])==int(r['groups'])*int(r['keys'])
    assert int(r['exact'])*int(r['keys'])<=int(r['correct'])<=int(r['nq'])
    if k=='update':
        assert int(r['updated'])+int(r['retained'])==int(r['correct'])
    groups[key].append(r)
def pct(val):
    return round(100*val,3)
with open('summary.csv','w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['arm','keys','condition','task','removed','query_pct','whole_pct','min_whole','max_whole','constant_pct','updated_pct','retained_pct','replay_intervals'])
    for (arm,n,c,t,a),g in groups.items():
        assert sorted(int(r['seed']) for r in g)==sorted(list(seeds)*(4 if c=='update' else 1))
        def ratio(num,den):
            return sum(int(r[num]) for r in g)/sum(int(r[den]) for r in g)
        exact=[mean(int(r['exact'])/int(r['groups']) for r in g if int(r['seed'])==s) for s in seeds]
        replay=mean(sum(x[2] for x in log(arm,s)['trace']) for s in seeds) if arm in policies else ''
        w.writerow([arm,n,c,t,a,pct(ratio('correct','nq')),pct(ratio('exact','groups')),pct(min(exact)),
                    pct(max(exact)),pct(ratio('constant','varied')),pct(ratio('updated','groups')) if c=='update' else '',
                    pct(ratio('retained','groups')/(int(n)-1)) if c=='update' else '',replay])
print('PASS: 305 records, 5 seeds, matched task A/B sample streams, replay decisions')
