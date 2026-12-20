"""Predefined readouts and no-label early-stop simulation."""
import csv,json,hashlib
from statistics import mean
from train import torch,Network,JOBS,OUT,data,labels

def write(path,rows):
    with open(path,'w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def check():
    starts,samples={},{}
    for mode,kind,s in JOBS:
        path=OUT/f'{mode}-{kind}-{s}.jsonl'
        records=[json.loads(line) for line in path.read_text().splitlines()]
        assert [r['step'] for r in records]==[1,100,250,500,750,1000]
        rng=torch.Generator().manual_seed(s+800)
        h=hashlib.sha256()
        for i in range(1,1001):
            h.update(torch.randint(6144,65536,(64,),generator=rng).numpy().tobytes())
        assert records[-1]['samples']==h.hexdigest()
        if kind!='ctm':
            assert starts.setdefault((mode,s),records[0]['init'])==records[0]['init']
    assert len(starts)==6

def record(job,length,policy,steps,h):
    mode,kind,s=job
    assert h.shape==(2048,length)
    return dict(mode=mode,kind=kind,seed=s,length=length,policy=policy,steps=steps,
        correct=int(h.sum()),tail=int(h[:,-4:].sum()),exact=int(h.all(1).sum()))

@torch.no_grad()
def test(job,sets):
    mode,kind,seed=job
    model=Network(*job)
    model.load_state_dict(torch.load(OUT/('-'.join(map(str,job))+'.pt'),map_location='cpu',weights_only=True))
    model.eval()
    out=[]
    for n,x in sets.items():
        if mode=='full' and n!=16:
            continue
        y=labels(x)
        logits=torch.cat([model(chunk,ticks=32) for chunk in x.split(128)])
        assert torch.isfinite(logits).all()
        torch.testing.assert_close(model(x[:128],ticks=32),logits[:128],atol=1e-5,rtol=1e-5)
        pred=logits.argmax(-1)
        if mode=='stream':
            assert torch.equal(model(x[:128,:16]).argmax(-1),pred[:128,:8])
            out.append(record(job,n,'sequential',n//2,pred.flatten(1,2)==y))
        else:
            for step in (4,8,16,32):
                out.append(record(job,n,str(step),step,pred[:,step-1]==y))
            # First two consecutive identical whole predictions, with a hard cap at tick 8.
            stable=(pred[:,1:8]==pred[:,:7]).all(-1)
            stable[:,-1]=True
            idx=stable.long().argmax(1)+1
            selected=pred[torch.arange(len(x)),idx]
            out.append(record(job,n,'stable',float((idx+1).float().mean()),selected==y))
    return out

if __name__=='__main__':
    check()
    x,y=data()
    assert torch.unique(x,dim=0).shape[0]==65536
    g=torch.Generator().manual_seed(20261220)
    longer=torch.randint(2,(2048,64),generator=g).float()*2-1
    sets={16:x[4096:6144],32:longer[:,:32],64:longer}
    rows=[r for job in JOBS for r in test(job,sets)]
    assert len(rows)==72
    write('scores.csv',rows)
    summary=[]
    for mode,kind,seed in JOBS:
        if seed!=42:
            continue
        group=[r for r in rows if r['kind']==kind and r['mode']==mode]
        for r in group:
            if r['seed']!=42:
                continue
            n=r['length']
            batch=[b for b in group if b['policy']==r['policy'] and b['length']==n]
            assert [b['seed'] for b in batch]==[42,43,44]
            def avg(k,d):
                return round(mean(b[k] for b in batch)*100/d,4)
            summary.append(dict(mode=mode,kind=kind,length=n,policy=r['policy'],
                ticks=round(mean(b['steps'] for b in batch),4),position_pct=avg('correct',2048*n),
                tail_pct=avg('tail',8192),exact_pct=avg('exact',2048)))
    assert len(summary)==24
    write('summary.csv',summary)
