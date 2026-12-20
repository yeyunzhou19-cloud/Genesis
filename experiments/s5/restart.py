"""Measure accumulated state effects using the same adapted 16-bit controller."""
from fit import torch,SEEDS,csv
from parity import network
from pathlib import Path

@torch.no_grad()
def run():
    x=torch.randint(2,(1024,512),generator=torch.Generator().manual_seed(4312026)).float()*2-1
    y=(x.cumprod(1)<0).long()
    rows=[]
    for s in SEEDS:
        m=network('stream','cmm',s)
        file=Path('..')/('s3' if s<45 else 's4')/'runs'/f'stream-cmm-{s}.pt'
        m.load_state_dict(torch.load(file,map_location='cpu',weights_only=True))
        m.eval()
        blocks=x.reshape(-1,16)
        local=torch.cat([m(b).flatten(1,2).argmax(-1) for b in blocks.split(512)]).view(1024,32,16)
        # Carry only predicted parity across boundaries. No ground truth in the carry.
        carry=torch.zeros(1024,dtype=torch.long)
        parts=[]
        for part in local.unbind(1):
            corrected=part^carry[:,None]
            parts.append(corrected)
            carry=corrected[:,-1]
        hits=torch.cat(parts,1)==y
        for n in (16,64,128,256,512):
            rows.append([s,n,int(hits[:,:n].all(1).sum()),int(hits[:,:n].sum())])
    with open('restart.csv','w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['seed','length','exact','correct'])
        w.writerows(rows)
if __name__=='__main__':
    run()
