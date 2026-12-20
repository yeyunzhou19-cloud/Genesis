"""Aggregate counts, checking the causal and correction invariants."""
from collections import defaultdict
import csv
from statistics import mean

def read(name,n):
    with open(name+'.csv') as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==n
    return rows

def output(name,rows):
    with open(name+'.csv','w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def group(rows,keys):
    d=defaultdict(list)
    for r in rows:
        d[tuple(r[k] for k in keys)].append(r)
    for key,records in d.items():
        assert sorted(int(x['seed']) for x in records)==[42,43,44,45,46]
        yield dict(zip(keys,key)),records

def pct(x):
    return round(x*100,4)

def run():
    raw=read('streams',2100)
    periods=[]
    for key,rs in group(raw,['keys','regime','lag','method','begin','end']):
        acc=[int(r['correct'])/int(r['total']) for r in rs]
        periods.append(dict(**key,pct=pct(mean(acc)),low=pct(min(acc)),high=pct(max(acc)),
                       bypass_pct=pct(mean(int(r['bypass'])/int(r['total']) for r in rs)) if rs[0]['bypass'] else ''))
    output('windows',periods)
    totals=[]
    for k in ('4','16'):
        for reg in ('stable','shift'):
            for lag in ('1','5','99'):
                for method in ('vote','frozen','rolling','cmm','bayes'):
                    rows=[r for r in raw if (r['keys'],r['regime'],r['lag'],r['method'])==(k,reg,lag,method)]
                    def acc(times):
                        g=[r for r in rows if int(r['begin']) in times]
                        return pct(sum(int(r['correct']) for r in g)/sum(int(r['total']) for r in g))
                    totals.append(dict(keys=k,regime=reg,lag=lag,method=method,pre=acc([0]),
                            first4=acc([8,24]),next4=acc([12,28]),last8=acc([16,32]),post=acc([8,12,16,24,28,32])))
    output('summary',totals)
    fixes=[]
    for key,g in group(read('repairs',300),['keys','lag','method','start']):
        for r in g:
            assert int(r['after'])-int(r['before'])==int(r['fixed'])-int(r['broken'])
            if key['lag']=='99' or key['method'] in ('vote','frozen'):
                assert r['fixed']==r['broken']=='0'
        fixes.append(dict(**key,**{k:pct(mean(int(r[k]) for r in g)/1024) for k in ('before','after','fixed','broken')}))
    output('correction',fixes)
    alarms=[]
    for key,g in group(read('alarms',180),['keys','regime','lag','method']):
        count=sum(int(r['alarms']) for r in g)
        alarms.append(dict(**key,alarm_pct=pct(count/5120),delay=round(sum(int(r['sum_delay']) for r in g)/count,3) if count else ''))
    output('detection',alarms)
    print('PASS: 2100 stream intervals, 300 correction and 180 alarm rows')
if __name__=='__main__':
    run()
