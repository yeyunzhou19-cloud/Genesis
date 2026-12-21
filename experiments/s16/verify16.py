from evaluate16 import *
from memory16 import TextMemory

def check_cache():
    seq=[1,2,3,1,2,3,1,2,4,1,2,5]
    mask=[False]*len(seq)
    mask[2]=True
    for m in MODES:
        a,_=cache(seq,m,mask)
        b,_=cache(seq[:7]+[9]*5,m,mask)
        assert torch.equal(a[:7],b[:7])
        if m=='repair':
            assert a[4,3]==1 and a[4,4]==0
        if m=='noisy':
            assert a[4,4]==1
    mem=TextMemory(10,'repair')
    mem.observe(2,[(1,1)],3,4)
    mem.observe(3,[(1,1)],3,3)
    mem.resolve(5)
    assert mem.counters[1,1]=={3:1,4:1}
    mem.check()

@torch.inference_mode()
def verify():
    check_cache()
    snapshots=0
    seen={}
    for k,t,s in JOBS:
        trace=json.loads((ROOT/'runs'/f'{k}-{t}-{s}.json').read_text())
        for r in trace:
            assert seen.setdefault((s,r['step']),r['sha'])==r['sha']
        for i in set([STEPS,STEPS//t]):
            m=load(tag(k,t,s,i))
            snapshots+=1
            x=encode(TEST['other'][:L]).view(1,L)
            alt=x.clone()
            alt[:,6:]=(alt[:,6:]+271)%V
            torch.testing.assert_close(m(x,t)[:,:6],m(alt,t)[:,:6],atol=1e-6,rtol=1e-5)
    assert snapshots==22
    print('PASS 22 snapshots, paired training windows, prefix and delayed memory checks',flush=True)
    with open(ROOT/'scores.csv') as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==len({tuple(r[k] for k in ('kind','ticks','seed','step','doc','mode')) for r in rows})==230
    for r in rows:
        for key in ('ticks','seed','step','n','hits','correct','han_n','han_correct'):
            r[key]=int(r[key])
        r['bits']=float(r['bits'])
        assert r['n']==int((encode(TEST[r['doc']])[1:]!=0).sum())
        assert 0<=r['han_correct']<=r['correct']<=r['n'] and 0<=r['hits']<=r['n']
    with open(ROOT/'summary.csv') as f:
        assert list(csv.DictReader(f))==[{k:str(v) for k,v in r.items()} for r in summary(rows)]
    for doc,txt in TEST.items():
        frames={TRAIN[j:j+L+1] for j in range(len(TRAIN)-L)}
        print(doc,'known',int((encode(txt)[1:]!=0).sum()),'matching 13-character windows',
              sum(txt[i:i+L+1] in frames for i in range(len(txt)-L)),'of',len(txt)-L)
    print('PASS 230 score rows')

if __name__=='__main__':
    assert __debug__
    verify()
