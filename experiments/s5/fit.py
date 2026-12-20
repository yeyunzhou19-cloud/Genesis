"""S5 recurrent controls. Separate optimizer at task switch for all S5 arms."""
import sys,json,hashlib,csv
from pathlib import Path
import multiprocessing as mp
S4=Path(__file__).resolve().parent.parent/'s4'
sys.path.insert(0,str(S4))
from memory import Memory,examples,torch,nn
SEEDS=range(42,47)
ARMS=('variable','uniform','paired','separate','replay')
OUT=Path('runs')

class Study(Memory):
    def __init__(self,arm,seed):
        super().__init__('cmm',seed)
        if arm!='variable':
            self.load_state_dict(torch.load(S4/f'memory/cmm-{seed}-ab-400.pt',weights_only=True,map_location='cpu'))
        self.independent=arm in ('separate','replay')
        if self.independent:
            self.query=nn.Linear(32,2)
            with torch.no_grad():
                self.query.weight.copy_(self.head.weight[:2])
                self.query.bias.copy_(self.head.bias[:2])

    def predict(self,x,skip=False):
        st=tuple(v.expand(len(x),*v.shape[1:]) for v in self.cell.initialize_state())
        for inp in x.unbind(1):
            if skip and not inp.any():
                continue
            z,st=self.cell(inp,st)
        a=self.head(z).reshape(len(x),4,2)
        return a,self.query(z) if self.independent else a[:,0]

def fit(job):
    arm,s=job
    model=Study(arm,s)
    opt=torch.optim.AdamW(model.parameters(),lr=.001)
    tasks=[examples(False,d) for d in range(5)]
    ((x,y),(q,a))=tasks[1]
    valid=torch.where(y.sum(1)==2)[0]
    # Rebuild the first 64 entries of the original A training stream, including duplicates.
    old=torch.randint(len(x),(64,),generator=torch.Generator().manual_seed(100*s))
    rng=torch.Generator().manual_seed(100*s+1)
    delays=torch.Generator().manual_seed(700+s)
    replay=torch.Generator().manual_seed(800+s)
    copy=torch.Generator().manual_seed(100*s)
    digest=hashlib.sha256()
    tag=f'{arm}-{s}'
    log=[]
    for step in range(1,401):
        opt.zero_grad()
        if arm=='variable':
            d=int(torch.randint(0,5,(1,),generator=delays))
            xx,yy=tasks[d][0]
            idx=torch.randint(len(xx),(32,),generator=copy)
            logits=model.predict(xx[idx])[0]
            target=yy[idx]
        else:
            if arm=='uniform':
                idx=torch.randint(len(q),(32,),generator=rng)
            else:
                ids=valid[torch.randint(len(valid),(8,),generator=rng)]
                idx=(4*ids[:,None]+torch.arange(4)).flatten()
                assert a[idx].sum()==16
            target=a[idx]
            batch=q[idx]
            if arm=='replay':
                r=old[torch.randint(64,(8,),generator=replay)]
                batch=torch.cat((batch,x[r]))
            ca,cb=model.predict(batch)
            logits=cb[:32]
        digest.update(idx.numpy().tobytes())
        loss=nn.functional.cross_entropy(logits.reshape(-1,2),target.flatten())
        if arm=='replay':
            loss=loss+.25*nn.functional.cross_entropy(ca[32:].reshape(-1,2),y[r].flatten())
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        if step in (1,100,200,300,400):
            log.append([step,loss.item(),digest.hexdigest()])
    torch.save(model.state_dict(),OUT/(tag+'.pt'))
    (OUT/(tag+'.json')).write_text(json.dumps(log)+'\n')
    print(tag,flush=True)
if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    with mp.get_context('fork').Pool(8) as pool:
        pool.map(fit,[(arm,s) for s in SEEDS for arm in ARMS],chunksize=1)
