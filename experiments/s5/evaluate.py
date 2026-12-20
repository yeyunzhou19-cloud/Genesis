from fit import torch,Study,SEEDS,ARMS,examples,OUT,csv,json
from statistics import mean
from collections import defaultdict

@torch.no_grad()
def evaluate():
    rows=[]
    sets={d:examples(True,d) for d in (0,1,4,8,16)}
    for seed in SEEDS:
        digests=set()
        for arm in ('base',)+ARMS:
            m=Study(arm,seed)
            if arm!='base':
                tag=f'{arm}-{seed}'
                m.load_state_dict(torch.load(OUT/(tag+'.pt'),map_location='cpu',weights_only=True))
                log=json.loads((OUT/(tag+'.json')).read_text())
                assert log[-1][0]==400
                if arm in ('paired','separate','replay'):
                    digests.add(log[-1][2])
            m.eval()
            for d,((x,y),(q,a)) in sets.items():
                for skip in ([False,True] if arm in ('base','variable') else [False]):
                    ca,_=m.predict(x,skip)
                    _,cb=m.predict(q,skip)
                    assert torch.isfinite(ca).all() and torch.isfinite(cb).all()
                    h=ca.argmax(-1)==y
                    p=cb.argmax(1).reshape(-1,4)
                    hit=p==a.reshape(-1,4)
                    rows.append([arm,seed,d,int(skip),int(h.all(1).sum()),int(hit.sum()),
                                 int(hit[y.sum(1)==2].sum()),int(hit.all(1).sum()),int((p==p[:,:1]).all(1).sum())])
        assert len(digests)==1
    with open('scores.csv','w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['arm','seed','delay','skip','copy','query','balanced','all_keys','constant'])
        w.writerows(rows)

def summary():
    groups=defaultdict(list)
    for path in ('scores.csv','slots.csv'):
        with open(path) as f:
            for r in csv.DictReader(f):
                groups[(r.get('arm','slots'),r['delay'],r['skip'])].append(r)
    with open('summary.csv','w') as f:
        w=csv.writer(f,lineterminator='\n')
        rates=dict(copy=128,query=512,balanced=192,all_keys=128,constant=128)
        w.writerow(['arm','delay','skip']+[k+'_pct' for k in rates])
        for key,rows in groups.items():
            assert sorted(int(r['seed']) for r in rows)==list(SEEDS)
            w.writerow([*key,*[round(100*mean(int(r[k]) for r in rows)/n,4) if k in rows[0] else '' for k,n in rates.items()]])
if __name__=='__main__':
    evaluate()
    summary()
