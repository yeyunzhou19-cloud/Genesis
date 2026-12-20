"""Independent checkpoint and sample checks, and deterministic CSV aggregation."""
import csv
from replay import *
from collections import defaultdict
from statistics import median,mean

def read(path,n):
    with open(path) as f:
        data=list(csv.DictReader(f))
    assert len(data)==n
    return data

def summarize(path,n,keys,metrics,dest):
    grouped=defaultdict(list)
    for row in read(path,n):
        grouped[tuple(row[k] for k in keys)].append(row)
    summary=[]
    for key,group in grouped.items():
        assert sorted(int(r['seed']) for r in group)==list(SEEDS)
        item=dict(zip(keys,key))
        for metric,denom in metrics.items():
            ratios=[100*int(r[metric])/(denom if isinstance(denom,int) else int(r[denom])) for r in group]
            assert min(ratios)>=0 and max(ratios)<=100
            item[metric+'_pct']=round(mean(ratios),4)
            if metric=='exact':
                item['min_pct']=round(min(ratios),4)
                item['max_pct']=round(max(ratios),4)
        if 'ms' in group[0]:
            item['ms_median']=median(float(r['ms']) for r in group)
        summary.append(item)
    write(dest,summary)

def check():
    for s in SEEDS:
        hashes=set()
        for p in POL:
            data=json.loads((OUT/f'{p}-{s}.json').read_text())
            hashes.add(data['stream'])
            idx=data['indices']
            assert len(idx)==(0 if p=='none' else 800)
            assert all(0<=i<256 for i in idx)
            assert all(len(set(idx[i:i+4]))==4 for i in range(0,len(idx),4))
        assert len(hashes)==1
        a,b=torch.load(OUT/f'forecast-{s}.pt',weights_only=True)
        assert a.shape==(5120,7) and b.shape==(5120,) and torch.isfinite(a).all()
        predictor().load_state_dict(torch.load(OUT/f'policy-{s}.pt',weights_only=True))
        tiny=ex.Net('slots8',s)
        tiny.load_state_dict(torch.load(OUT/f'compact-{s}.pt',weights_only=True))
        assert sum(p.numel() for p in tiny.parameters())==139
        full=load_model('joint8',s,f'repeated-{s}')
        for cond in ('clean','repeat'):
            x,y=problems(4,cond)
            with torch.no_grad():
                torch.testing.assert_close(tiny(x),full(x,ablate='core'))
                pred=tiny(x).argmax(1)
            refs=[r for r in read('prune.csv',40) if r['model']=='compact' and r['condition']==cond and int(r['seed'])==s]
            assert len(refs)==2 and all(int(r['correct'])==int((pred==y).sum()) for r in refs)
    assert len(list(OUT.glob('*.pt')))==45
    summarize('prune.csv',40,['condition','model','batch'],dict(correct=768,exact=192),'prune-summary.csv')
    summarize('replay.csv',150,['policy','task','condition'],dict(correct=768,exact=192),'replay-summary.csv')
    summarize('combined.csv',80,['policy','task','condition'],dict(correct=3840,exact=960),'combined-summary.csv')
    summarize('ablate.csv',20,['policy','task','condition'],dict(correct=3840,exact=960),'ablate-summary.csv')
    summarize('transfer.csv',205,['task','condition','size','method'],dict(hits='total'),'transfer-summary.csv')
    print('PASS: 45 tensor files, matched streams and replay budgets, compact predictions and 495 records')
if __name__=='__main__':
    check()
