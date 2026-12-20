"""Evaluate the same 1024 prefixes for every checkpoint, with a causality check."""
import csv,sys
import multiprocessing as mp
from parity import torch,network,checkpoint,KINDS,SEEDS

@torch.inference_mode()
def score(pair):
    k,s=pair
    model=network('stream',k,s)
    model.load_state_dict(torch.load(checkpoint(k,s),weights_only=True,map_location='cpu'))
    model.eval()
    x=torch.randint(2,(1024,512),generator=torch.Generator().manual_seed(4312026)).float()*2-1
    y=(x.cumprod(1)<0).long()
    assert torch.equal(y,(x<0).long().cumsum(1)%2)
    pred=torch.cat([model(b).flatten(1,2).argmax(-1) for b in x.split(256)])
    hits=pred==y
    rows=[]
    for length in (16,64,128,256,512):
        assert torch.equal(pred[:8,:length],model(x[:8,:length]).flatten(1,2).argmax(-1))
        h=hits[:,:length]
        rows.append(dict(kind=k,seed=s,params=sum(p.numel() for p in model.parameters()),length=length,
                        n=len(h),exact=int(h.all(1).sum()),correct=int(h.sum()),tail16=int(h[:,-16:].sum())))
    print(k,s,flush=True)
    return rows

if __name__=='__main__':
    with mp.get_context('fork').Pool(int(sys.argv[1]) if len(sys.argv)>1 else 3) as pool:
        rows=sum(pool.map(score,[(k,s) for k in KINDS for s in SEEDS],chunksize=1),[])
    with open('lengths.csv','w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
