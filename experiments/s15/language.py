"""Character-level, document-disjoint next-token pilot on Genesis research notes."""
from pathlib import Path
import sys, hashlib, json, math, time, csv
from multiprocessing import get_context
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'s3'))
from train import torch, nn, ContinuousThoughtMachine, ContinuousMemoryMachine
F=nn.functional
TRAIN=range(1,11)
TEST=range(11,15)
DOCS={i:(ROOT.parent/f's{i}'/'README.md').read_text() for i in [*TRAIN,*TEST]}
VOCAB=['<unk>']+sorted(set(''.join(DOCS[i] for i in TRAIN)))
ID={c:i for i,c in enumerate(VOCAB)}
V=len(ID)
def encode(text):
    return torch.tensor([ID.get(c,0) for c in text])
L,B,STEPS=16,12,240
SEEDS=(42,43)
WIDTH={'ctm':380,'cmm':260,'transformer':176}

class LM(nn.Module):
    def __init__(self,kind):
        super().__init__()
        self.kind=kind
        d=WIDTH[kind]
        self.embed=nn.Embedding(V,d)
        if kind=='transformer':
            self.pos=nn.Parameter(torch.randn(L,d)*.02)
            self.layers=nn.ModuleList(nn.TransformerEncoderLayer(d,4,4*d,0.,batch_first=True,norm_first=True) for _ in range(2))
            self.register_buffer('mask',torch.ones(L,L,dtype=torch.bool).triu(1))
        else:
            if kind=='ctm':
                self.cell=ContinuousThoughtMachine(d,d,4,0.)
            else:
                self.cell=ContinuousMemoryMachine(d,d,4,0.,num_long_term_memory_tokens=4,memory_update_gate=True)
            with torch.no_grad():
                self.cell(torch.zeros(1,d),self.cell.initialize_state())
        self.head=nn.Sequential(nn.LayerNorm(d),nn.Linear(d,V))

    def forward(self,x,ticks=1):
        h=self.embed(x)
        if self.kind=='transformer':
            assert ticks==1
            h=h+self.pos[:x.shape[1]]
            for layer in self.layers:
                h=layer(h,src_mask=self.mask[:x.shape[1],:x.shape[1]])
            return self.head(h)
        state=tuple(v.expand(len(x),*v.shape[1:]) for v in self.cell.initialize_state())
        out=[]
        for part in h.unbind(1):
            for _ in range(ticks):
                z,state=self.cell(part,state)
            out.append(z)
        return self.head(torch.stack(out,1))

def params(model):
    return sum(p.numel() for p in model.parameters())

def fit(job):
    kind,seed=job
    torch.manual_seed(seed)
    net=LM(kind)
    windows=torch.cat([encode(DOCS[i]).unfold(0,L+1,1) for i in TRAIN])
    gen=torch.Generator().manual_seed(seed+200)
    opt=torch.optim.AdamW(net.parameters(),lr=.001)
    trace=[]
    digest=hashlib.sha256()
    tag=f'{kind}-{seed}'
    start=time.monotonic()
    for step in range(1,STEPS+1):
        ids=torch.randint(len(windows),(B,),generator=gen)
        digest.update(ids.numpy().tobytes())
        batch=windows[ids]
        opt.zero_grad(set_to_none=True)
        logits=net(batch[:,:-1])
        loss=F.cross_entropy(logits.flatten(0,1),batch[:,1:].flatten())
        loss.backward()
        nn.utils.clip_grad_norm_(net.parameters(),1,error_if_nonfinite=True)
        opt.step()
        if step==1 or step%40==0:
            trace.append([step,loss.item()])
            print(tag,step,round(loss.item(),3),round(time.monotonic()-start,1),flush=True)
    # Evaluate the distributed half-precision snapshot after conversion to fp32.
    snapshot={k:v.half() if v.is_floating_point() else v for k,v in net.state_dict().items()}
    torch.save(snapshot,ROOT/'runs'/f'{tag}.pt')
    (ROOT/'runs'/f'{tag}.json').write_text(json.dumps(dict(parameters=params(net),sample_sha256=digest.hexdigest(),loss=trace))+'\n')

if __name__=='__main__':
    print(V,sum(len(DOCS[i]) for i in TRAIN),{k:params(LM(k)) for k in WIDTH})
    if '--train' in sys.argv:
        with get_context('fork').Pool(3) as pool:
            pool.map(fit,[(k,s) for s in SEEDS for k in ('cmm','ctm','transformer')])
