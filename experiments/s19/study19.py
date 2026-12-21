"""One shuffled, book-disjoint pass. One target per within-book transition."""
from pathlib import Path
import sys, time, hashlib, csv, math
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'s18'))
import study18 as s
from study18 import torch,nn,F,depth,TRAIN,BOOKS,TEST,VAL,vocab,encode
from models.cells.cmm import MemoryUpdater
L=B=16
SEED=42
KINDS=('ctm','hybrid','gru','weighted')
def data():
    blocks=[]
    for k in TRAIN:
        a=encode(BOOKS[k])
        pad=(-(len(a)-1))%L
        blocks.append(F.pad(a,(0,pad),value=-100).unfold(0,L+1,L))
    buf=torch.cat(blocks)
    gen=torch.Generator().manual_seed(42042)
    return buf[torch.randperm(len(buf),generator=gen)]
def parts(batch):
    return batch[:,:-1].clamp_min(0),batch[:,1:]
def init(cell,n):
    return tuple(t.expand(n,*t.shape[1:]) for t in cell.initialize_state())
class Hybrid(nn.Module):
    """CTM updates every character. CMM's four slots feed the next block."""
    def __init__(self):
        super().__init__()
        d=208
        self.emb=nn.Embedding(s.V,d)
        self.cell=depth.ContinuousThoughtMachine(d,d,4,0.)
        with torch.no_grad():
            self.cell(torch.zeros(1,d),self.cell.initialize_state())
        self.down=nn.Linear(d,48)
        self.memory=MemoryUpdater(48,4,4,1,memory_update_gate=True)
        self.start=nn.Parameter(torch.randn(1,4,48)*.01)
        self.up=nn.Linear(48,d,bias=False)
        self.head=nn.Sequential(nn.LayerNorm(d),nn.Linear(d,s.V))
    def forward(self,x,disable=False):
        state=init(self.cell,len(x))
        mem=self.start.expand(len(x),-1,-1)
        out=[]
        for i,v in enumerate(self.emb(x).unbind(1)):
            if i%4==0:
                if i and not disable:
                    _,mem=self.memory(self.down(torch.stack(out[-4:],1)),mem)
                context=self.up(mem.mean(1))
            h,state=self.cell(v+context,state)
            out.append(h)
        return self.head(torch.stack(out,1))
def make(k):
    torch.manual_seed(SEED)
    if k=='hybrid':
        return Hybrid()
    return s.model('gru' if k=='weighted' else k)
def write(name,rows):
    with (ROOT/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
def weights(k):
    w=torch.ones(s.V)
    if k=='weighted':
        for i,c in enumerate(vocab):
            if i>500 and '\u4e00'<=c<='\u9fff':
                w[i]=2
    return w
def fit(k):
    blocks=data()
    batches=blocks.split(B)
    end=len(batches)
    m=make(k)
    print(k,depth.counts(m),end,flush=True)
    optimizer=torch.optim.AdamW(m.parameters(),lr=.001)
    w=weights(k)
    h=hashlib.sha256()
    seen=0
    t=time.monotonic()
    with (ROOT/'runs'/f'{k}.csv').open('w') as f:
        log=csv.writer(f,lineterminator='\n')
        log.writerow(['step','targets','loss','seconds','digest'])
        for i,batch in enumerate(batches,1):
            h.update(batch.numpy().tobytes())
            x,y=parts(batch)
            seen+=int((y!=-100).sum())
            optimizer.zero_grad(set_to_none=True)
            logits=m(x)
            loss=F.cross_entropy(logits.flatten(0,1),y.flatten(),weight=w)
            loss.backward()
            nn.utils.clip_grad_norm_(m.parameters(),1,error_if_nonfinite=True)
            optimizer.step()
            mark=i in (5000,12500,end)
            sec=round(time.monotonic()-t,3)
            log.writerow([i,seen,round(loss.item(),7),sec,h.hexdigest() if mark else ''])
            if mark:
                torch.save(m.state_dict(),ROOT/'runs'/f'{k}-{i}.pt')
            if i%500==0 or mark:
                f.flush()
                print(k,i,seen,sec,flush=True)
    assert seen==sum(len(BOOKS[k])-1 for k in TRAIN)
if __name__=='__main__':
    fit(sys.argv[1])
