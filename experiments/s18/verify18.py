"""Validate splits, matched exposure, causal prefixes and the endpoint tables."""
import evaluate18 as e
from evaluate18 import ROOT,torch,SEED,TRAIN,TEST,VAL,BOOKS,POINTS,STEPS,B,L,ids,fragments,read,summarize,ALL,MILESTONES

def check_training(root,kinds):
    common={}
    for k in kinds:
        rows=read(root/'runs'/f'{k}.csv')
        assert [int(r['step']) for r in rows]==list(range(STEPS+1))
        assert all(0<float(r['loss'])<100 for r in rows[1:])
        assert [int(r['step']) for r in rows if r['bpc']]==list(POINTS)
        for r in rows:
            if r['bpc']:
                assert common.setdefault(int(r['step']),r['digest'])==r['digest']
                assert 0<=int(r['han_correct'])<=int(r['correct'])<=int(r['known'])<=2048
    return common

@torch.no_grad()
def check_test(root,kinds):
    e.ROOT=root
    e.RUNS=root/'runs'
    records=read(root/'fragments.csv')
    assert len(records)==len(kinds)*len(TEST)*len(MILESTONES)*128
    ix={(a['kind'],int(a['step']),int(a['book']),int(a['fragment'])):a for a in records}
    assert len(records)==len(ix)
    for doc in TEST:
        batch=fragments(doc,128)
        for k in kinds:
            for step in MILESTONES:
                for i in range(128):
                    r=ix[k,step,doc,i]
                    assert int(r['known'])==int((batch[i,1:]!=0).sum())
                    assert int(r['han_correct'])<=int(r['correct'])<=int(r['known'])
    assert [{k:str(v) for k,v in r.items()} for r in summarize(records)]==read(root/'test.csv')
    for k in kinds:
        for step in MILESTONES:
            model=e.load(k,step)
            x=fragments(TEST[0],128)[:2,:-1]
            y=x.clone()
            y[:,33:]=(x[:,33:]+91)%len(ids)
            torch.testing.assert_close(model(x)[:,:33],model(y)[:,:33])
    print(root.name,len(records),'fragment counts passed')

if __name__=='__main__':
    assert __debug__
    assert len(BOOKS)==14 and set(TRAIN).isdisjoint((*TEST,VAL))
    assert sum(len(BOOKS[k]) for k in TRAIN)==6439627
    common=check_training(ROOT,ALL)
    assert all(common[int(r['step'])]==r['digest'] for r in read(ROOT/'coverage.csv')+read(ROOT/'counts.csv'))
    repeated=check_training(ROOT/'replica',('ctm','gru'))
    assert repeated[STEPS]!=common[STEPS]
    for book in TEST:
        for i in range(1,129):
            a=len(BOOKS[book])*i//129
            assert all(BOOKS[book][a:a+65] not in BOOKS[k] for k in TRAIN)
    groups=read(ROOT/'errors.csv')
    for step in MILESTONES:
        sub=[r for r in groups if int(r['step'])==step]
        assert len(sub)==4
        for han_only in (False,True):
            names=('han','han_correct') if han_only else ('known','correct')
            raw=[r for r in read(ROOT/'fragments.csv') if r['kind']=='ctm' and int(r['step'])==step]
            for key,ref in zip(('targets','correct'),names):
                assert sum(int(r[key]) for r in sub if not han_only or r['group'].startswith('han_'))==sum(int(r[ref]) for r in raw)
    check_test(ROOT,ALL)
    check_test(ROOT/'replica',('ctm','gru'))
    print('PASS: 7 training histories, 21 snapshots, causal checks, book separation')
