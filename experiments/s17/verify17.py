from policy import *
import repeat,benchmark

def read(file):
    with (ROOT/file).open() as f:
        return list(csv.DictReader(f))

def convert(rows,ints,floats=()):
    for r in rows:
        for k in ints:
            r[k]=int(r[k])
        for k in floats:
            r[k]=float(r[k])
    return rows

def compare(rows,name):
    assert [{k:str(v) for k,v in r.items()} for r in rows]==read(name)

@torch.inference_mode()
def verify():
    assert __debug__
    assert all(txt[:128] not in TRAIN for txt in [CAL,*TEST.values()])
    x,y=batches(TEST['same'])
    r=random_plan(8,719)
    a=x[:8].clone()
    a[:,6:]=(a[:,6:]+7)%V
    for seed in SEEDS:
        trainrows=read(f'runs/train-{seed}.csv')
        assert len(trainrows)==128 and all(sorted(z['depths'])==list('111111222444') for z in trainrows)
        engine=Engine(seed)
        for p in POLICIES:
            pred,steps=engine.forward(p,x[:8],r)
            changed,other=engine.forward(p,a,r)
            assert torch.equal(steps[:,:6],other[:,:6])
            torch.testing.assert_close(pred[:,:6],changed[:,:6])
            if p in ('one','two','four'):
                torch.testing.assert_close(pred,engine.m(x[:8],int(steps[0,0])))
            if p in ('random','confidence','gain'):
                for i in range(8):
                    z,used=engine.forward(p,x[i:i+1],r[i:i+1])
                    assert torch.equal(used[0],steps[i])
                    torch.testing.assert_close(z[0],pred[i],atol=.0002,rtol=.0002)
    rows=convert(read('blocks.csv'),['seed','block','n','hits','han','han_hits','one','two','four'],['bits'])
    assert len(rows)==len({(r['doc'],r['seed'],r['policy'],r['block']) for r in rows})==720
    for row in rows:
        assert row['one']+row['two']+row['four']==240
        assert row['han_hits']<=row['hits']<=row['n']
    compare(summarize(rows),'summary.csv')
    timed=convert(read('timing.csv'),['seed','rep','windows','positions','known','hits'],['seconds'])
    assert len(timed)==54 and all(r['windows']*L==r['positions'] and r['hits']<=r['known']<=r['positions'] for r in timed)
    compare(benchmark.aggregate(timed),'timing-summary.csv')
    print('PASS: training depth, causal prefixes, single vs batched execution, 720 blocks, 54 timings',flush=True)
    generated=convert(read('continuations.csv'),['seed','start','period'],['repeat_pct'])
    assert len(generated)==144
    for r in generated:
        assert len(r['text'])==repeat.SIZE
        assert repeat.repetition(list(r['text']))==(r['repeat_pct'],r['period'])
    compare(repeat.aggregate(generated),'repeat-summary.csv')
    print('PASS: 144 continuations')

if __name__=='__main__':
    verify()
