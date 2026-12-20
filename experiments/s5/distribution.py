"""Post-hoc comparison: same slots, same four queries per item, all contents."""
from pathlib import Path
from slots import Slots,examples,torch,nn,SEEDS,csv

@torch.no_grad()
def score(model,s):
    rows=[]
    for d in (1,8,32):
        (_,v),(q,a)=examples(True,d)
        for skip in (0,1):
            p=model(q,skip).argmax(-1).reshape(-1,4)
            h=p==a.view(-1,4)
            rows.append([s,d,skip,int(h.sum()),int(h[v.sum(1)==2].sum()),int(h.all(1).sum()),int((p==p[:,:1]).all(1).sum())])
    return rows

def run():
    out=Path('extra')
    out.mkdir(exist_ok=True)
    (_,v),(x,y)=examples(False,1)
    rows=[]
    for seed in SEEDS:
        torch.manual_seed(seed)
        model=Slots()
        opt=torch.optim.AdamW(model.parameters(),lr=.03)
        g=torch.Generator().manual_seed(seed*100+1)
        for step in range(400):
            idx=(torch.randint(len(v),(8,),generator=g)[:,None]*4+torch.arange(4)).flatten()
            opt.zero_grad()
            loss=nn.functional.cross_entropy(model(x[idx]),y[idx])
            loss.backward()
            opt.step()
        torch.save(model.state_dict(),out/f'all-{seed}.pt')
        rows.extend(score(model,seed))
    with open('distribution.csv','w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['seed','delay','skip','query','balanced','all_keys','constant'])
        w.writerows(rows)
if __name__=='__main__':
    run()
