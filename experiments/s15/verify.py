from score import *

@torch.inference_mode()
def verify():
    assert __debug__ and not set(TRAIN)&set(TEST)
    assert len(set(DOCS.values()))==len(DOCS)
    train_grams={DOCS[d][j:j+17] for d in TRAIN for j in range(len(DOCS[d])-16)}
    exact=sum(DOCS[d][j:j+17] in train_grams for d in TEST for j in range(len(DOCS[d])-16))
    print('matching training windows',exact,'/',sum(len(DOCS[d])-16 for d in TEST))
    for d in TEST:
        seq=encode(DOCS[d]).tolist()
        x=memory(seq)
        end=len(seq)//2
        other=seq[:end]+[3]*(len(seq)-end)
        assert torch.equal(memory(other)[:end],x[:end])
        assert (x[:2]==0).all()
    assert memory([1,2,3,1,2,4])[-1,3]==1
    expected=0
    for s in SEEDS:
        checks=[]
        for k in WIDTH:
            model=load(k,s)
            log=json.loads((ROOT/'runs'/f'{k}-{s}.json').read_text())
            assert log['parameters']==params(model) and log['loss'][-1][0]==STEPS
            checks.append(log['sample_sha256'])
            x=encode(DOCS[11][:L]).unsqueeze(0)
            alt=x.clone()
            alt[:,8:]=(alt[:,8:]+10)%V
            for t in ((1,) if k=='transformer' else (1,2,4)):
                torch.testing.assert_close(model(x,t)[:,:8],model(alt,t)[:,:8],atol=1e-6,rtol=1e-5)
                expected+=len(TEST)*3
        assert len(set(checks))==1
    rows=[]
    with (ROOT/'scores.csv').open() as f:
        for r in csv.DictReader(f):
            for k in ('seed','ticks','doc','n','unknown','hits','correct'):
                r[k]=int(r[k])
            r['bits']=float(r['bits'])
            assert r['n']+r['unknown']==len(DOCS[r['doc']])-1
            assert r['n']==int((encode(DOCS[r['doc']])[1:]!=0).sum())
            assert math.isfinite(r['bits']) and 0<=r['correct']<=r['n']
            rows.append(r)
    assert len(rows)==len({(r['seed'],r['model'],r['ticks'],r['doc'],r['memory']) for r in rows})==expected+3*len(TEST)
    with (ROOT/'summary.csv').open() as f:
        assert list(csv.DictReader(f))==[{k:str(v) for k,v in r.items()} for r in summary(rows)]
    from chinese import selected
    with (ROOT/"chinese.csv").open() as f:
        subset=list(csv.DictReader(f))
    assert len(subset)==84
    masks={d:int(selected(d).sum()) for d in TEST}
    for r in subset:
        for k in ("ticks","n","correct"):
            r[k]=int(r[k])
        r["bits"]=float(r["bits"])
        assert r["n"]==masks[int(r["doc"])] and r["ticks"]==1
    with (ROOT/"chinese-summary.csv").open() as f:
        assert list(csv.DictReader(f))==[{k:str(v) for k,v in r.items()} for r in summary(subset)]
    print("PASS",len(subset),"Han rows")
    ref=[r for r in rows if r['model']=='counts' and r['memory']=='off']
    print('known, OOV, cache hits:',[sum(r[k] for r in ref) for k in ('n','unknown','hits')])
    print('PASS',len(rows),'rows, six snapshots, paired sampling and causal prefix checks')

if __name__=='__main__':
    verify()
