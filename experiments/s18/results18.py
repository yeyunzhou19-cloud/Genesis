"""Consolidate primary and secondary tests into one auditable table."""
from evaluate18 import *
from statistics import mean
def main():
    res=[]
    for prefix,seed in (('',42),('replica/',43)):
        for r in read(prefix+'test.csv'):
            if r['book']=='0':
                res.append(dict(seed=seed,model=r['kind'],step=r['step'],accuracy=r['accuracy'],
                    han_pct=r['han_accuracy'],comma_pct=r['comma_pct'],bpc=r['bpc']))
    table=read('counts.csv')
    for i in MILESTONES:
        group=[r for r in table if int(r['step'])==i]
        def total(k):
            return sum(int(r[k]) for r in group)
        n=total('known')
        res.append(dict(seed=42,model='counts',step=i,
                  accuracy=round(100*total('correct')/n,4),
                  han_pct=round(100*total('han_correct')/total('han'),4),
                  comma_pct=round(100*total('comma')/n,4),
                  bpc=round(sum(float(r['bpc'])*int(r['known']) for r in group)/n,5)))
    write('summary.csv',res)
    metrics=[]
    gen=read('samples.csv')
    for k in ALL:
        rows=read(f'runs/{k}.csv')
        for r in rows:
            if not r['bpc']:
                continue
            i=int(r['step'])
            seg=rows[max(1,i-99):i+1]
            scores=[float(z['repeat_pct']) for z in gen if z['kind']==k and int(z['step'])==i]
            metrics.append(dict(kind=k,step=i,params=depth.counts(model(k if k!='ctm12' else 'ctm')),
                train_bpc=round(mean(float(x['loss']) for x in seg)/math.log(2),4) if seg else '',
                val_bpc=round(float(r['bpc']),5),accuracy=round(100*int(r['correct'])/int(r['known']),4),
                han_pct=round(100*int(r['han_correct'])/int(r['han']),4),
                comma_pct=round(100*int(r['comma'])/int(r['known']),4),
                seconds=r['seconds'],repeat_pct=round(mean(scores),3) if scores else ''))
    write('validation.csv',metrics)
if __name__=='__main__':
    main()
