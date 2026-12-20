"""Post-hoc paired stress test: hold length fixed and vary distractor content."""
from evaluate import problems,write
from experiment import *

@torch.no_grad()
def probe(job):
    arm,s=job
    m=load_model(arm,s).eval()
    x,y=problems(4,'repeat')
    assert x.shape==(768,14,10)
    rows=[]
    for mode in ('opposite','same','blank','random','reject'):
        xx=x.clone()
        if mode=='same':
            xx[:,5:-1,6]*=-1
        elif mode=='blank':
            xx[:,5:-1]=0
        elif mode=='random':
            xx[:,5:-1,6]=torch.randint(2,(len(y),8),generator=torch.Generator().manual_seed(31415))*2-1
        elif mode=='reject':
            # Diagnostic only: use explicit untrusted tag to omit all marked steps.
            valid=xx[0,:,7]>=0
            assert ((xx[:,:,7]>=0)==valid).all()
            xx=xx[:,valid]
        logits=torch.cat([m(b) for b in xx.split(256)])
        h=(logits.argmax(1)==y).view(-1,4)
        rows.append(dict(arm=arm,seed=s,mode=mode,correct=int(h.sum()),whole=int(h.all(1).sum())))
    return rows

if __name__=='__main__':
    with mp.get_context('fork').Pool(5) as pool:
        rows=sum(pool.map(probe,[(a,s) for a in ('joint8','slots8','core') for s in SEEDS]),[])
    with open('scores.csv') as f:
        refs={(r['arm'],int(r['seed'])):int(r['correct']) for r in csv.DictReader(f) if r['scenario']=='repeat'}
    assert all(r['correct']==refs[r['arm'],r['seed']] for r in rows if r['mode']=='opposite')
    write('interference.csv',rows)
