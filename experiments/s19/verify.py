"""Rebuild each book from shuffled targets and compare every stream."""
from evaluate import *
def coverage():
    assert not set(TRAIN)&set((*DOCS,VAL))
    blocks=data()
    order=torch.randperm(len(blocks),generator=torch.Generator().manual_seed(42042))
    buf=blocks[order.argsort()]
    start=0
    info=[]
    for doc in TRAIN:
        seq=encode(BOOKS[doc])
        n=math.ceil((len(seq)-1)/L)
        part=buf[start:start+n]
        assert torch.equal(part[:,0],seq[:-1:L])
        targets=part[:,1:].reshape(-1)
        assert torch.equal(targets[:len(seq)-1],seq[1:])
        assert (targets[len(seq)-1:]==-100).all()
        info.append(dict(doc=doc,chars=len(seq),targets=len(seq)-1,blocks=n,pad=int((targets==-100).sum())))
        start+=n
    assert start==len(blocks) and sum(r['targets'] for r in info)==6439616
    for doc in DOCS:
        for text in examples(doc):
            assert all(text not in BOOKS[k] for k in TRAIN)
        if doc in TEST:
            assert torch.equal(test(doc)[:,1:].reshape(-1,64),s.fragments(doc,128)[:,1:])
    return info
def check():
    assert coverage()==[{k:int(v) for k,v in row.items()} for row in read('coverage.csv')]
    runs={k:read(f'runs/{k}.csv') for k in KINDS}
    continuations=[read(f'runs/tick{t}.csv') for t in (1,2)]
    assert all(len(v)==STEPS[-1] for v in runs.values())
    assert all(len(v)==1500 for v in continuations)
    h=hashlib.sha256()
    extra=hashlib.sha256()
    seen=0
    for i,b in enumerate(data().split(B),1):
        h.update(b.numpy().tobytes())
        n=int((b[:,1:]!=-100).sum())
        seen+=n
        for rows in runs.values():
            r=rows[i-1]
            assert int(r['step'])==i and int(r['targets'])==seen and 0<float(r['loss'])<100
            if i in STEPS:
                assert r['digest']==h.hexdigest()
        if 5000<i<=6500:
            extra.update(b.numpy().tobytes())
            for rows in continuations:
                r=rows[i-5001]
                assert int(r['step'])==i-5000 and r['digest']==extra.hexdigest()
                assert int(r['targets'])==n and 0<float(r['loss'])<100
    counts=read('counts.csv')
    assert len(counts)==9
    for r in counts:
        train=runs['gru'][int(r['step'])-1]
        assert r['digest']==train['digest'] and r['targets']==train['targets']
    rows=read('fragments.csv')
    assert len(rows)==len(list(jobs()))*384
    assert [{k:str(v) for k,v in a.items()} for a in summarize(rows)]==read('summary.csv')
    assert len({(r['kind'],r['step'],r['mode'],r['doc'],r['fragment']) for r in rows})==len(rows)
    for k,i,mode in jobs():
        m=load(k,i)
        x=test(NEW)[:3,:-1]
        with torch.no_grad():
            base=forward(m,k,mode,x)
            for j in (1,4,5,8,12,15):
                z=x.clone()
                z[:,j:]=(z[:,j:]+17)%s.V
                torch.testing.assert_close(base[:,:j],forward(m,k,mode,z)[:,:j])
            if k=='hybrid' and mode=='normal':
                off=m(x,disable=True)
                torch.testing.assert_close(base[:,:4],off[:,:4])
                assert not torch.allclose(base[:,4:],off[:,4:])
    print('PASS: 11 books, 6439616 targets, 4 runs, 2 continuations, 16 snapshots, 19 conditions, 7296 fragments')
if __name__=='__main__':
    assert __debug__
    if '--coverage' in sys.argv:
        write('coverage.csv',coverage())
    else:
        check()
