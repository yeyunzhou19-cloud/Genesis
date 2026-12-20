"""Genesis S6. Six named keys, binary values, one query per sequence."""
import sys,itertools,hashlib,json,csv
from pathlib import Path
import multiprocessing as mp
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'s3'))
from train import torch,nn,ContinuousMemoryMachine
SEEDS=range(42,47)
ARMS=('joint4','joint8','core','slots4','slots8')
OUT=Path('runs')
K=6

def orders(n,test):
    return torch.tensor([p for p in itertools.permutations(range(K),n)
                         if ((p[1]-p[0])%K==1)==test])
TRAIN=orders(4,False)

def make(keys,values,query,flip,noise=1,task=0):
    # flip is the index of an overwritten entry, or -1. Distractors contradict queried value.
    b,n=keys.shape
    idx=torch.arange(b)
    x=torch.zeros(b,n+noise+2,10)
    x[:,:n,:6]=nn.functional.one_hot(keys,6)
    x[:,:n,6]=2*values-1
    x[:,:n,7]=1
    update=flip>=0
    x[update,n]=x[idx[update],flip[update]]
    x[update,n,6]*=-1
    target=values[idx,query]^(flip==query).long()
    key=keys[idx,query]
    if noise:
        x[:,n+1:-1,:6]=nn.functional.one_hot(key,6).unsqueeze(1)
        x[:,n+1:-1,6]=(1-2*target[:,None]).float()
        x[:,n+1:-1,7]=-1
    x[:,-1,:6]=nn.functional.one_hot(key,6)
    x[:,-1,8]=1
    x[:,-1,9]=task
    return x,target^task

def batch(rng,size=32,task=0):
    def draw(n,*dims):
        return torch.randint(n,(size,*dims),generator=rng)
    keys=TRAIN[draw(len(TRAIN))]
    values=draw(2,4)
    q=draw(4)
    flip=torch.where(draw(2).bool(),draw(4),-1)
    x,y=make(keys,values,q,flip,1,task)
    # One third blank. All other distractor values are independent random bits.
    noise=draw(3)
    x[noise==0,-2]=0
    x[noise!=0,-2,6]=draw(2)[noise!=0].float()*2-1
    return x,y

class Net(nn.Module):
    def __init__(self,arm,s):
        super().__init__()
        self.core=not arm.startswith('slots')
        self.slots=arm!='core'
        if self.core:
            torch.manual_seed(s)
            self.cell=ContinuousMemoryMachine(10,32,4,0.,num_long_term_memory_tokens=4,memory_update_gate=True)
            self.head=nn.Linear(32,2)
            self.gate=nn.Linear(32,1) if self.slots else None
            if self.slots:
                nn.init.zeros_(self.gate.weight)
                nn.init.zeros_(self.gate.bias)
            torch.manual_seed(s+200)
            st=self.cell.initialize_state()
            with torch.no_grad():
                self.cell(torch.zeros(1,10),st)
        if self.slots:
            torch.manual_seed(s+100)
            w=int(arm[-1])
            self.write=nn.Linear(7,w)
            self.read=nn.Linear(6,w)
            self.output=nn.Linear(w,2)
            self.context=nn.Parameter(torch.tensor(0.))

    def forward(self,x,ablate=None):
        b=len(x)
        if self.core:
            st=tuple(v.expand(b,*v.shape[1:]) for v in self.cell.initialize_state())
            for token in x.unbind(1):
                z,st=self.cell(token,st)
            a=self.head(z)
        if self.slots:
            mem=x.new_zeros(b,self.write.out_features)
            for token in x[:,:-1].unbind(1):
                g=self.write(torch.cat((token[:,:6],token[:,7:8]),1)).sigmoid()
                mem=mem+g*(token[:,6:7]-mem)
            r=self.read(x[:,-1,:6]).softmax(-1)
            c=self.output(mem*r)*(1+self.context*x[:,-1,9:10])
        if not self.core or ablate=='core':
            return c
        if not self.slots or ablate=='slots':
            return a
        return a+2*self.gate(z).sigmoid()*c

def optimizer(m):
    slow,fast=[],[]
    for name,p in m.named_parameters():
        (slow if name.startswith(('cell.','head.','gate.')) else fast).append(p)
    return torch.optim.AdamW([{'params':slow,'lr':.001},{'params':fast,'lr':.03}])

def update(m,opt,x,y):
    opt.zero_grad()
    loss=nn.functional.cross_entropy(m(x),y)
    loss.backward()
    nn.utils.clip_grad_norm_(m.parameters(),1.,error_if_nonfinite=True)
    opt.step()
    return loss.item()

def train(job):
    arm,s=job
    m=Net(arm,s)
    opt=optimizer(m)
    rng=torch.Generator().manual_seed(300+s)
    h=hashlib.sha256()
    log=[]
    for i in range(1,501):
        x,y=batch(rng)
        h.update(x.numpy().tobytes()+y.numpy().tobytes())
        loss=update(m,opt,x,y)
        if i in (1,100,250,500):
            log.append([i,loss,h.hexdigest(),sum(p.numel() for p in m.parameters())])
    tag=f'{arm}-{s}'
    torch.save(m.state_dict(),OUT/(tag+'.pt'))
    (OUT/(tag+'.json')).write_text(json.dumps(log)+'\n')
    print(tag,flush=True)

def load_model(arm,s,tag=None):
    m=Net(arm,s)
    path=OUT/((tag or f'{arm}-{s}')+'.pt')
    m.load_state_dict(torch.load(path,weights_only=True,map_location='cpu'))
    return m

if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    jobs=[(arm,s) for arm in ARMS for s in SEEDS]
    with mp.get_context('fork').Pool(8) as pool:
        pool.map(train,jobs,chunksize=1)
