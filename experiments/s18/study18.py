"""CPU study, same windows, one recurrent update per input character."""
import sys,hashlib,json,csv,time,os
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'s16'))
import depth
from depth import torch,nn,F
torch.set_num_threads(1)
L=64
B=4
STEPS=5000
SEED=42
V=2000
KINDS=('ctm','cmm','gru','transformer')
POINTS=(0,32,64,128,256,512,1024,1500,2000,2500,3000,3500,4000,4500,5000)
VAL=24032
TEST=(23950,25327)

def corpus():
    books={}
    for line in (ROOT/'sources.sha256').read_text().splitlines():
        digest,p=line.split()
        raw=(ROOT/p).read_bytes()
        assert hashlib.sha256(raw).hexdigest()==digest
        t=raw.decode('utf-8-sig')
        books[int(Path(p).stem)]=''.join(t[t.index('第一回'):t.index('*** END OF THE PROJECT')].split())
    return books

BOOKS=corpus()
TRAIN=[k for k in BOOKS if k not in (VAL,*TEST)]
vocab=['<unk>']+[c for c,n in Counter(''.join(BOOKS[k] for k in TRAIN)).most_common(V-1)]
ids={c:i for i,c in enumerate(vocab)}
def encode(text):
    return torch.tensor([ids.get(c,0) for c in text])
def fragments(k,n):
    doc=BOOKS[k]
    return torch.stack([encode(doc[len(doc)*i//(n+1):len(doc)*i//(n+1)+L+1]) for i in range(1,n+1)])
def windows():
    # Concatenate token arrays only; explicitly exclude windows that cross a boundary.
    tokens=torch.cat([encode(BOOKS[k]) for k in TRAIN])
    offset=0
    starts=[]
    for k in TRAIN:
        starts.append(torch.arange(offset,offset+len(BOOKS[k])-L))
        offset+=len(BOOKS[k])
    return tokens.unfold(0,L+1,1),torch.cat(starts)
class GRU(nn.Module):
    def __init__(self):
        super().__init__()
        d=196
        self.emb=nn.Embedding(V,d)
        self.core=nn.GRU(d,d,batch_first=True)
        self.head=nn.Sequential(nn.LayerNorm(d),nn.Linear(d,V))
    def forward(self,x):
        return self.head(self.core(self.emb(x))[0])
class Single(depth.Model):
    def forward(self,x):
        return super().forward(x,1)

def model(k):
    depth.L=L
    depth.WIDTH['transformer']=136
    torch.manual_seed(SEED)
    return GRU() if k=='gru' else Single(k)

@torch.no_grad()
def measure(m,batch):
    m.eval()
    x=batch[:,:-1]
    y=batch[:,1:]
    p=torch.cat([m(z) for z in x.split(16)])
    valid=y!=0
    han=torch.tensor([len(c)==1 and '\u4e00'<=c<='\u9fff' for c in vocab])[y]
    guess=p.argmax(2)
    hit=guess==y
    bpc=F.cross_entropy(p[valid],y[valid]).item()/0.69314718056
    m.train()
    return dict(known=int(valid.sum()),correct=int((hit&valid).sum()),han=int(han.sum()),
                han_correct=int((hit&han).sum()),comma=int(((guess==ids['，'])&valid).sum()),bpc=bpc)
def fit(k):
    m=model(k)
    opt=torch.optim.AdamW(m.parameters(),lr=.001)
    gen=torch.Generator().manual_seed(42000+SEED)
    val=fragments(VAL,32)
    data,starts=windows()
    h=hashlib.sha256()
    base=ROOT/'runs'
    start=time.monotonic()
    with (base/f'{k}.csv').open('w') as log:
        for i in range(STEPS+1):
            if i:
                ix=starts[torch.randint(len(starts),(B,),generator=gen)]
                h.update(ix.numpy().tobytes())
                b=data[ix]
                opt.zero_grad(set_to_none=True)
                loss=F.cross_entropy(m(b[:,:-1]).flatten(0,1),b[:,1:].flatten())
                loss.backward()
                nn.utils.clip_grad_norm_(m.parameters(),1,error_if_nonfinite=True)
                opt.step()
            if i in POINTS:
                result=measure(m,val)
                print(k,i,round(result['bpc'],3),round(time.monotonic()-start,2),flush=True)
                snap={key:v.half() if v.is_floating_point() else v for key,v in m.state_dict().items()}
                torch.save(snap,base/f'{k}-{i}.pt')
            else:
                result={name:'' for name in ('known','correct','han','han_correct','comma','bpc')}
            row=dict(step=i,loss=loss.item() if i else '',seconds=round(time.monotonic()-start,4),
                digest=h.hexdigest() if i in POINTS else '',**result)
            if not i:
                w=csv.DictWriter(log,fieldnames=row,lineterminator='\n')
                w.writeheader()
            w.writerow(row)
            if i in POINTS or i%25==0:
                log.flush()
if __name__=='__main__':
    print(sum(len(BOOKS[k]) for k in TRAIN),{k:depth.counts(model(k)) for k in KINDS},flush=True)
    with depth.get_context('fork').Pool(len(sys.argv[1:] or KINDS)) as pool:
        pool.map(fit,sys.argv[1:] or KINDS)
