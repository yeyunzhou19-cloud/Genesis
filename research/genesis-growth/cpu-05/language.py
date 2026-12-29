"""Byte-level causal language model on local prose. No download or GPU."""
import copy, hashlib, json, math, re, tempfile
from pathlib import Path
import torch
from torch import nn
from torch.nn import functional as F

torch.set_num_threads(1)
ROOT = Path(__file__).resolve().parents[2]/'genesis-constitution/full'
D,T,B = 64,64,8
PRE,N = 500,240
SEEDS = (17,29,43)


def corpus(lang):
    raw = (ROOT/f'Constitution.{lang}.md').read_bytes()
    sections = re.split(r'<a id="s\d+"></a>',raw.decode())[1:]
    assert len(sections)==31
    def text(parts):
        data = '\n'.join(s.strip() for part in parts for s in part.splitlines()
                         if s.strip() and not s.startswith(('#','<','|')))
        return torch.tensor(list(data.encode()),dtype=torch.long)
    return text(sections[:26]),text(sections[26:]),hashlib.sha256(raw).hexdigest()


class Block(nn.Module):
    def __init__(self):
        super().__init__()
        self.norm1,self.norm2 = nn.LayerNorm(D),nn.LayerNorm(D)
        self.qkv = nn.Linear(D,3*D,bias=False)
        self.out = nn.Linear(D,D,bias=False)
        self.up = nn.Linear(D,4*D,bias=False)
        self.down = nn.Linear(4*D,D,bias=False)

    def forward(self,x):
        b,t,d = x.shape
        q,k,v = self.qkv(self.norm1(x)).reshape(b,t,3,4,d//4).permute(2,0,3,1,4)
        z = F.scaled_dot_product_attention(q,k,v,is_causal=True)
        x = x+self.out(z.transpose(1,2).reshape(b,t,d))
        return x+self.down(F.gelu(self.up(self.norm2(x))))


class LM(nn.Module):
    def __init__(self,depth=3):
        super().__init__()
        self.emb = nn.Embedding(256,D)
        self.pos = nn.Parameter(.02*torch.randn(T,D))
        self.blocks = nn.Sequential(*(Block() for _ in range(depth)))
        self.head = nn.Sequential(nn.LayerNorm(D),nn.Linear(D,256,bias=False))

    def forward(self,x):
        return self.head(self.blocks(self.emb(x)+self.pos[:x.size(1)]))


def expand(model,zero=True):
    child = copy.deepcopy(model)
    layer = copy.deepcopy(child.blocks[-1])
    if zero:
        nn.init.zeros_(layer.out.weight)
        nn.init.zeros_(layer.down.weight)
    child.blocks.append(layer)
    return child


def fit(model,train,seed,n,old):
    gen = torch.Generator().manual_seed(seed)
    opt = torch.optim.AdamW(model.parameters(),lr=.002)
    model.train()
    for _ in range(n):
        samples = []
        for seq,count in zip(train,(old,B-old)):
            starts = torch.randint(len(seq)-T,(count,1),generator=gen)
            samples.append(seq[starts+torch.arange(T+1)])
        data = torch.cat(samples)
        loss = F.cross_entropy(model(data[:,:-1]).flatten(0,1),data[:,1:].reshape(-1))
        if not torch.isfinite(loss):
            raise ValueError('nonfinite loss')
        opt.zero_grad(set_to_none=True)
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(),1.)
        opt.step()


def windows(seq):
    n = (len(seq)-1)//T*T
    return seq[:n].view(-1,T),seq[1:n+1].reshape(-1)


@torch.no_grad()
def evaluate(model,tests,reference=None):
    model.eval()
    scores,logits = [],[]
    for seq in tests:
        x,y = windows(seq)
        pred = torch.cat([model(b) for b in x.split(16)]).flatten(0,1)
        logits.append(pred)
        scores.append(F.cross_entropy(pred,y).item()/math.log(2))
    result = dict(en=scores[0],zh=scores[1],mean=sum(scores)/2)
    if reference is not None:
        result['max_difference'] = max((a-b).abs().max().item() for a,b in zip(logits,reference))
    return result,logits


def cost(depth):
    return 3*B*(depth*(12*T*D*D+2*T*T*D)+T*D*256)


def checkpoint(model,path,depth):
    torch.save(model.state_dict(),path)
    restored = LM(depth)
    restored.load_state_dict(torch.load(path,weights_only=True),strict=True)
    return restored


def run(seed):
    torch.manual_seed(seed)
    train,tests,_ = zip(*(corpus(l) for l in ('en','zh')))
    base = LM()
    fit(base,train,seed+100,PRE,B)
    initial,reference = evaluate(base,tests)
    with tempfile.TemporaryDirectory() as folder:
        base = checkpoint(base,Path(folder)/'parent.pt',3)
        child = checkpoint(expand(base),Path(folder)/'child.pt',4)
    for model in (base,child):
        if evaluate(model,tests,reference)[0]['max_difference']!=0:
            raise ValueError('checkpoint drift')
    copied = expand(base,False)
    row = dict(seed=seed,base=initial,identity=evaluate(child,tests,reference)[0],
               copy=evaluate(copied,tests,reference)[0],arms={})
    for name,model,n,old in [
        ('same_steps',copy.deepcopy(base),N,2),
        ('same_budget',copy.deepcopy(base),round(N*cost(4)/cost(3)),2),
        ('copy',copied,N,2),('identity',child,N,2),
        ('no_replay',expand(base),N,0)]:
        fit(model,train,seed+200,n,old)
        row['arms'][name] = dict(steps=n,old_per_batch=old,macs=n*cost(len(model.blocks)),
                                 **evaluate(model,tests)[0])
    return row


if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    from multiprocessing import get_context
    with ProcessPoolExecutor(max_workers=3,mp_context=get_context('spawn')) as workers:
        rows = list(workers.map(run,SEEDS))
    info = {}
    for l in ('en','zh'):
        a,b,digest = corpus(l)
        info[l] = dict(train=len(a),held=len(b),scored=len(windows(b)[1]),sha256=digest)
    print(json.dumps(dict(torch=torch.__version__,corpus=info,runs=rows,
                          params=[sum(p.numel() for p in LM(d).parameters()) for d in (3,4)]),
                     indent=2,allow_nan=False))
