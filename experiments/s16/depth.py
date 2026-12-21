"""S16. One input embedding followed by zero-input recurrent updates."""
from collections import Counter
from pathlib import Path
import sys,hashlib,json,time,csv,io
from multiprocessing import get_context
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'s3'))
from train import torch,nn,ContinuousMemoryMachine,ContinuousThoughtMachine
F=nn.functional
def book(num):
    text=(ROOT/'data'/f'{num}.txt').read_text(encoding='utf8')
    return ''.join(text[text.index('第一回'):text.index('*** END OF THE PROJECT')].split())
x=book(23962)
a=x.index('第八一回')
TRAIN=x[:a]
TEST={'later':x[a:a+4801],'other':book(23950)[:4801]}
VOCAB=['<unk>']+[c for c,n in Counter(TRAIN).most_common(1999)]
ID={c:i for i,c in enumerate(VOCAB)}
V=len(ID)
L,B,STEPS=12,24,128
WIDTH={'ctm':216,'cmm':180,'transformer':148}
JOBS=[(k,t,s) for s in (42,43) for k,t in [('cmm',4),('ctm',4),('cmm',2),('ctm',2),('cmm',1),('ctm',1),('transformer',1)]]
def encode(seq):
    return torch.tensor([ID.get(c,0) for c in seq])
def tag(k,t,s,step):
    return f'{k}-{t}-{s}-{step}'
def counts(m):
    return sum(p.numel() for p in m.parameters())

class Model(nn.Module):
    def __init__(self,k):
        super().__init__()
        self.kind=k
        d=WIDTH[k]
        self.emb=nn.Embedding(V,d)
        if k=='transformer':
            self.pos=nn.Parameter(torch.randn(L,d)*.02)
            self.layers=nn.ModuleList(nn.TransformerEncoderLayer(d,4,4*d,0.,batch_first=True,norm_first=True) for _ in range(2))
            self.register_buffer('mask',torch.ones(L,L,dtype=torch.bool).triu(1))
        else:
            self.cell=(ContinuousMemoryMachine(d,d,4,0.,num_long_term_memory_tokens=4,memory_update_gate=True)
                       if k=='cmm' else ContinuousThoughtMachine(d,d,4,0.))
            with torch.no_grad():
                self.cell(torch.zeros(1,d),self.cell.initialize_state())
        self.head=nn.Sequential(nn.LayerNorm(d),nn.Linear(d,V))

    def forward(self,ids,ticks):
        x=self.emb(ids)
        if self.kind=='transformer':
            assert ticks==1
            z=x+self.pos
            for layer in self.layers:
                z=layer(z,src_mask=self.mask)
        else:
            state=tuple(v.expand(len(x),*v.shape[1:]) for v in self.cell.initialize_state())
            blanks=torch.zeros_like(x[:,0])
            seq=[]
            for h in x.unbind(1):
                o,state=self.cell(h,state)
                for _ in range(ticks-1):
                    o,state=self.cell(blanks,state)
                seq.append(o)
            z=torch.stack(seq,1)
        return self.head(z)

def fit(job):
    k,t,s=job
    torch.manual_seed(s)
    net=Model(k)
    g=torch.Generator().manual_seed(42000+s)
    windows=encode(TRAIN).unfold(0,L+1,1)
    opt=torch.optim.AdamW(net.parameters(),lr=.001)
    digest=hashlib.sha256()
    trace=[]
    start=time.monotonic()
    for i in range(1,STEPS+1):
        idx=torch.randint(len(windows),(B,),generator=g)
        digest.update(idx.numpy().tobytes())
        batch=windows[idx]
        opt.zero_grad(set_to_none=True)
        y=net(batch[:,:-1],t)
        loss=F.cross_entropy(y.flatten(0,1),batch[:,1:].flatten())
        loss.backward()
        nn.utils.clip_grad_norm_(net.parameters(),1,error_if_nonfinite=True)
        opt.step()
        if i==1 or i%32==0:
            trace.append(dict(step=i,loss=loss.item(),sha=digest.hexdigest()))
        if i in (STEPS//t,STEPS):
            path=ROOT/'runs'/tag(k,t,s,i)
            torch.save({n:v.half() if v.is_floating_point() else v for n,v in net.state_dict().items()},str(path)+'.pt')
            print(path.name,round(loss.item(),3),round(time.monotonic()-start,1),flush=True)
    (ROOT/'runs'/f'{k}-{t}-{s}.json').write_text(json.dumps(trace)+'\n')

if __name__=='__main__':
    print(len(TRAIN),V,{k:counts(Model(k)) for k in WIDTH},flush=True)
    if '--train' in sys.argv:
        with get_context('fork').Pool(4) as pool:
            pool.map(fit,JOBS,chunksize=1)
