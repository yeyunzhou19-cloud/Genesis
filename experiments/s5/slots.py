"""A separate four-slot memory. No target or key-matching code in forward."""
from fit import torch,nn,examples,SEEDS,OUT,csv

class Slots(nn.Module):
    def __init__(self):
        super().__init__()
        self.write=nn.Linear(5,4)
        self.read=nn.Linear(4,4)
        self.output=nn.Linear(4,2)
    def forward(self,x,skip=False):
        mem=x.new_zeros(len(x),4)
        for token in x[:,:-1].unbind(1):
            value=token[:,4:5]
            gate=self.write(torch.cat((token[:,:4],value.abs()),1)).sigmoid()
            if skip:
                gate=gate*value.abs()
            mem=mem+gate*(value-mem)
        weights=self.read(x[:,-1,:4]).softmax(-1)
        return self.output(mem*weights)

def run():
    rows=[]
    (_,v),(x,y)=examples(False,1)
    valid=torch.where(v.sum(1)==2)[0]
    for seed in SEEDS:
        torch.manual_seed(seed)
        model=Slots()
        opt=torch.optim.AdamW(model.parameters(),lr=.03)
        g=torch.Generator().manual_seed(seed*100+1)
        for step in range(400):
            idx=(valid[torch.randint(len(valid),(8,),generator=g)][:,None]*4+torch.arange(4)).flatten()
            opt.zero_grad()
            loss=nn.functional.cross_entropy(model(x[idx]),y[idx])
            loss.backward()
            opt.step()
        torch.save(model.state_dict(),OUT/f'slots-{seed}.pt')
        with torch.no_grad():
            for d in (0,1,4,8,16,32):
                (_,values),(q,a)=examples(True,d)
                balanced=values.sum(1)==2
                for skip in (False,True):
                    p=model(q,skip).argmax(1).reshape(-1,4)
                    h=p==a.view(-1,4)
                    rows.append([seed,d,int(skip),int(h.sum()),int(h[balanced].sum()),int(h.all(1).sum()),
                                 int((p==p[:,:1]).all(1).sum())])
    with open('slots.csv','w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['seed','delay','skip','query','balanced','all_keys','constant'])
        w.writerows(rows)
if __name__=='__main__':
    run()
