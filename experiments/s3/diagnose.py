"""Replay S2 CTM checkpoints, measuring position-wise prediction changes."""
from pathlib import Path
import csv,sys
S2=Path(__file__).resolve().parent.parent/'s2'
sys.path.insert(0,str(S2))
from run import torch,init,data

@torch.no_grad()
def diagnose():
    x,y=[a[2048:4096] for a in data()]
    with open(S2/'scores.csv') as f:
        scores=list(csv.DictReader(f))
    rows=[]
    for ticks in (8,16,32):
        for seed in (42,43,44):
            m=init('ctm',seed,ticks)
            m.load_state_dict(torch.load(S2/f'runs/ctm-{seed}-{ticks}-1000.pt',weights_only=True,map_location='cpu'))
            m.iterations=32
            m.eval()
            pred=torch.cat([m(b)[0].reshape(len(b),16,2,32).argmax(2) for b in x.split(128)])
            hits=pred==y[:,:,None]
            for step in (8,16,32):
                ref,=[r for r in scores if r['kind']=='ctm' and r['updates']=='1000' and
                      (int(r['seed']),int(r['train_ticks']),int(r['read_tick']))==(seed,ticks,step)]
                assert int(hits[:,:,step-1].sum())==int(ref['correct'])
            for t in range(32):
                h=hits[:,:,t]
                prev=hits[:,:,max(0,t-1)]
                for p in range(16):
                    rows.append([ticks,seed,t+1,p+1,int(h[:,p].sum()),int((prev[:,p]&~h[:,p]).sum()),
                                 int((~prev[:,p]&h[:,p]).sum())])
    with open('positions.csv','w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['train_ticks','seed','tick','position','correct','lost','recovered'])
        w.writerows(rows)
    for step in (1,4,8,16,32):
        g=[r for r in rows if r[0]==8 and r[2]==step]
        print(step,[round(sum(r[4] for r in g if i<r[3]<=i+4)/24576*100,2) for i in range(0,16,4)])
if __name__=='__main__':
    diagnose()
