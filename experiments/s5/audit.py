"""Independent count, stream and split checks using only the standard library."""
import csv,json
from pathlib import Path
from statistics import mean
from collections import Counter

def read(file):
    with open(file) as f:
        return list(csv.DictReader(f))

def main():
    scores=read('scores.csv')
    slots=read('slots.csv')
    totals=read('summary.csv')
    assert (len(scores),len(slots),len(totals))==(200,60,52)
    assert len({(r['arm'],r['delay'],r['skip']) for r in totals})==52
    for row in totals:
        k,d,skip=row['arm'],row['delay'],row['skip']
        g=[r for r in scores+slots if (r.get('arm','slots'),r['delay'],r['skip'])==(k,d,skip)]
        assert sorted(int(r['seed']) for r in g)==list(range(42,47))
        for name,n in [('query',512),('balanced',192),('all_keys',128),('constant',128),('copy',128)]:
            if name not in g[0]:
                continue
            vals=[int(r[name]) for r in g]
            assert min(vals)>=0 and max(vals)<=n
            assert abs(mean(vals)*100/n-float(row[name+'_pct']))<=.00005001
    baseline=read('../s4/memory.csv')
    drift=read('drift.csv')
    assert len(drift)==160
    for seed in range(42,47):
        for old in baseline:
            if old['order']=='ab' and old['updates']=='400' and old['kind']=='cmm' and old['seed']==str(seed):
                new,=[r for r in scores if r['arm']=='base' and r['seed']==str(seed) and r['delay']==old['delay'] and r['skip']=='0']
                assert all(old[k]==new[k] for k in ('query','balanced','all_keys'))
                assert new['copy']==old['copy_exact']
        remaining=1024
        for t in range(16,513,16):
            row,=[r for r in drift if int(r['seed'])==seed and int(r['length'])==t]
            remaining-=int(row['first_errors'])
            assert remaining==int(row['survivors'])
        old=json.loads(Path(f'../s4/memory/cmm-{seed}-ab.jsonl').read_text().splitlines()[-1])
        for arm,index in [('variable',0),('uniform',1)]:
            assert json.loads(Path(f'runs/{arm}-{seed}.json').read_text())[-1][-1]==old['samples'][index]
    overwrites=read('overwrite.csv')
    assert len(overwrites)==len({(r['seed'],r['key']) for r in overwrites})==20
    assert len(list(Path('runs').glob('*.pt')))==30
    print('PASS: S4 baseline counts, sample streams, 160 survival rows, 260 scores, 52 summaries, 20 overwrite rows, 30 checkpoints')
if __name__=='__main__':
    main()

def extra_checks():
    restarts=read('restart.csv')
    historical=read('drift.csv')
    assert len(restarts)==25
    for r in restarts:
        if r['length']=='16':
            prev,=[e for e in historical if e['length']=='16' and e['seed']==r['seed']]
            assert r['exact']==prev['survivors']
    assert len(read('distribution.csv'))==30
    assert len(list(Path('extra').glob('*.pt')))==5
    assert len(read('overwrite-all.csv'))==20
    print('PASS: 5 extra checkpoints, 30 distribution and 20 overwrite rows, 25 restart rows')

if __name__=='__main__':
    extra_checks()
