"""Replay robustness weights and validate controls, checkpoints and table coverage."""
from robustness import test
from continual import POLICIES
from experiment import *
from statistics import mean

def read(p):
    with open(p) as f:
        return list(csv.DictReader(f))

def main():
    assert len(list(OUT.glob('*.pt')))==50
    assert len(read('scores.csv'))==305 and len(read('summary.csv'))==46
    for s in SEEDS:
        for k in ARMS+POLICIES+('iid','repeated'):
            m=load_model(k if k in ARMS else 'joint8',s,f'{k}-{s}')
            assert all(torch.isfinite(p).all() for p in m.parameters())
    r=read('robustness.csv')
    assert len(r)==60
    for tag in ('iid','repeated'):
        for s in SEEDS:
            expect=[row for row in r if row['treatment']==tag and int(row['seed'])==s]
            assert [{k:str(v) for k,v in row.items()} for row in test(tag,s)]==expect
    for f,n in [('confirmation.csv',30),('interference.csv',75)]:
        rows=read(f)
        assert len(rows)==n
        if n==30:
            for tag in ('joint8','iid','repeated'):
                for cond in ('clean','repeat'):
                    sub=[a for a in rows if a['group']==tag and a['condition']==cond]
                    assert sorted(int(a['seed']) for a in sub)==list(SEEDS)
                    assert all(0<=int(a['exact'])*4<=int(a['correct'])<=3840 for a in sub)
                    print(tag,cond,round(mean(int(a['exact']) for a in sub)/9.6,3))
    print('PASS: 50 checkpoint loads, 60 robustness replays and result coverage')
if __name__=='__main__':
    main()
