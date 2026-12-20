"""Untrained operation: overwrite one key and read updated and untouched keys."""
from pathlib import Path
from slots import Slots
from fit import torch,examples,OUT,SEEDS,csv

@torch.no_grad()
def run(full=False):
    (_,values),(q,a)=examples(True,0)
    original=a.view(-1,4)
    out=[]
    for seed in SEEDS:
        m=Slots()
        m.load_state_dict(torch.load(Path('extra')/f'all-{seed}.pt' if full else OUT/f'slots-{seed}.pt',map_location='cpu',weights_only=True))
        for key in range(4):
            add=torch.zeros(len(q),1,7)
            add[:,0,key]=1
            add[:,0,4]=(1-2*original[:,key]).repeat_interleave(4)
            new=original.clone()
            new[:,key]=1-new[:,key]
            x=torch.cat([q[:,:4],add,q[:,-1:]],1)
            assert torch.equal(x[:,4,4]>0,new[:,key].repeat_interleave(4).bool())
            pred=m(x).argmax(1).view(-1,4)
            hits=pred==new
            out.append([seed,key,int(hits[:,key].sum()),int(hits.sum()-hits[:,key].sum()),int(hits.all(1).sum())])
    with open('overwrite-all.csv' if full else 'overwrite.csv','w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['seed','key','updated','untouched','all_keys'])
        w.writerows(out)
if __name__=='__main__':
    run()
    run(True)
