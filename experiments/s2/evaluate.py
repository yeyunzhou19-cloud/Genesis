"""Evaluate fixed endpoints only. Never select a tick or checkpoint by test accuracy."""
import csv,sys,hashlib,json
import multiprocessing as mp
from statistics import mean
from run import JOBS,OUT,data,init,torch

@torch.inference_mode()
def evaluate(job):
    kind,seed,t=job
    name=f'{kind}-{seed}-{t}'
    records=[json.loads(line) for line in (OUT/(name+'.jsonl')).read_text().splitlines()]
    assert [r['step'] for r in records]==[1,100,250,500,750,1000]
    model=init(*job)
    assert hashlib.sha256(b''.join(p.numpy().tobytes() for p in model.parameters())).hexdigest()==records[0]['init']
    x,y=data()
    test=slice(2048,4096)
    rows=[]
    for step in sorted({8000//t,1000}):
        model.load_state_dict(torch.load(OUT/f'{name}-{step}.pt',map_location='cpu',weights_only=True))
        model.eval()
        model.iterations=32
        batches=[]
        for chunk in x[test].split(128):
            logits,c,_=model(chunk)
            assert torch.isfinite(logits).all() and torch.isfinite(c).all()
            batches.append(logits.reshape(len(chunk),16,2,32).argmax(2))
        pred=torch.cat(batches)
        model.iterations=t
        direct=model(x[test][:128])[0].reshape(128,16,2,t).argmax(2)
        assert torch.equal(direct,pred[:128,:,:t])
        for read in (8,16,32):
            h=pred[:,:,read-1]==y[test]
            rows.append(dict(kind=kind,seed=seed,train_ticks=t,updates=step,
                budget=t*step,read_tick=read,n=len(h),correct=int(h.sum()),last4=int(h[:,-4:].sum()),
                exact=int(h.all(1).sum()),params=sum(p.numel() for p in model.parameters())))
    return rows

def check_logs():
    starts,samples={},{}
    for kind,seed,t in JOBS:
        lines=(OUT/f'{kind}-{seed}-{t}.jsonl').read_text().splitlines()
        for line in lines:
            r=json.loads(line)
            assert starts.setdefault((kind,seed),r['init'])==r['init']
            assert samples.setdefault((seed,r['step']),r['samples'])==r['samples']
    assert len(starts)==6 and len(samples)==18

def write(path,rows):
    with open(path,'w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

if __name__=='__main__':
    check_logs()
    with mp.get_context('fork').Pool(int(sys.argv[1]) if len(sys.argv)>1 else 3) as pool:
        rows=sum(pool.map(evaluate,JOBS,chunksize=1),[])
    assert len(rows)==90
    write('scores.csv',rows)
    summary=[]
    for k in ('ctm','lstm'):
        for t in (8,16,32):
            for u in sorted({8000//t,1000}):
                group=[r for r in rows if r['kind']==k and r['train_ticks']==r['read_tick']==t and r['updates']==u]
                assert [r['seed'] for r in group]==[42,43,44]
                def pct(field,width):
                    return round(mean(r[field]/(width*r['n']) for r in group)*100,4)
                summary.append(dict(kind=k,ticks=t,updates=u,budget=t*u,position_pct=pct('correct',16),
                    last4_pct=pct('last4',4),exact_pct=pct('exact',1),
                    **{f"exact_{r['seed']}":r['exact'] for r in group}))
    write('summary.csv',summary)
