"""Measure first observable parity errors, without inferring their hidden cause."""
from fit import torch,SEEDS,csv
from parity import network
from pathlib import Path

@torch.no_grad()
def run():
    x=torch.randint(2,(1024,512),generator=torch.Generator().manual_seed(4312026)).float()*2-1
    y=(x.cumprod(1)<0).long()
    with open('../s4/lengths.csv') as f:
        refs={(int(r['seed']),int(r['length'])):int(r['exact']) for r in csv.DictReader(f) if r['kind']=='cmm'}
    with open('drift.csv','w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['seed','length','survivors','first_errors','tail16_correct'])
        for s in SEEDS:
            m=network('stream','cmm',s)
            m.load_state_dict(torch.load(Path('..')/( 's3' if s<45 else 's4')/'runs'/f'stream-cmm-{s}.pt',map_location='cpu',weights_only=True))
            m.eval()
            h=torch.cat([m(b).flatten(1,2).argmax(-1) for b in x.split(256)])==y
            prev=len(x)
            for n in range(16,513,16):
                ok=int(h[:,:n].all(1).sum())
                if (s,n) in refs:
                    assert refs[s,n]==ok
                w.writerow([s,n,ok,prev-ok,int(h[:,n-16:n].sum())])
                prev=ok
            print(s,flush=True)
if __name__=='__main__':
    run()
