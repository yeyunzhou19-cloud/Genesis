"""S8: exchangeable recurrent trust scoring over *completed* feedback only."""
from pathlib import Path
import sys,json,hashlib
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'s7'))
from transfer import Lookup,pools
from replay import ex,torch,nn,mp,write,SEEDS
OUT=ROOT/'runs'
H=8
def lookup(s):
    m=Lookup()
    m.load_state_dict(torch.load(ROOT.parent/'s7'/'runs'/f'transfer-{s}.pt',weights_only=True)[0])
    return m.eval().requires_grad_(False)

class Trust(nn.Module):
    def __init__(self):
        super().__init__()
        self.cell=ex.ContinuousMemoryMachine(1,16,4,0.,num_long_term_memory_tokens=4,memory_update_gate=True)
        self.out=nn.Linear(16,1)
        with torch.no_grad():
            self(torch.zeros(2,H))
    def forward(self,h):
        x=h.reshape(-1,H)
        st=tuple(v.expand(len(x),*v.shape[1:]) for v in self.cell.initialize_state())
        for item in (x*2-1).unbind(1):
            z,st=self.cell(item[:,None],st)
        return self.out(z).reshape(h.shape[:-1])

def load(s):
    t=Trust()
    t.load_state_dict(torch.load(OUT/f'trust-{s}.pt',weights_only=True))
    return t.eval()

def retrieve(m,k,q,obs):
    scores=-((m.proj(k)-m.proj(q).unsqueeze(-2))**2).sum(-1)
    return (scores.softmax(-1).unsqueeze(-1)*obs).sum(-2)

def training(g,m):
    b=64
    ids=torch.rand((b,2048),generator=g).topk(4).indices
    k=pools[0][ids]
    idx=torch.randint(4,(b,),generator=g)
    q=k[torch.arange(b),idx]
    values=torch.randint(2,(b,4),generator=g)
    target=values[torch.arange(b),idx]
    rates=torch.tensor([.95,.55,.55])[torch.rand((b,3),generator=g).argsort(1)]
    # No change in half the episodes. Otherwise vary how much evidence is current.
    n=torch.where(torch.rand(b,generator=g)<.5,H,torch.randint(H,(b,),generator=g))
    past=torch.where(torch.arange(H)[None,None,:]>=H-n[:,None,None],rates[:,:,None],rates.roll(1,1)[:,:,None])
    history=(torch.rand((b,3,H),generator=g)<past).float()
    errors=torch.rand((b,4,3),generator=g)>=rates[:,None]
    obs=2*(values[:,:,None]^errors.long()).float()-1
    return history,retrieve(m,k,q,obs),target.float()

def fit(s):
    torch.manual_seed(s)
    m=lookup(s)
    t=Trust()
    opt=torch.optim.AdamW(t.parameters(),lr=.002)
    g=torch.Generator().manual_seed(8000+s)
    rows=[]
    for step in range(1,401):
        history,votes,y=training(g,m)
        opt.zero_grad()
        logits=3*(t(history).softmax(1)*votes).sum(1)
        loss=nn.functional.binary_cross_entropy_with_logits(logits,y)
        loss.backward()
        nn.utils.clip_grad_norm_(t.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        if step in (1,100,200,300,400):
            rows.append([step,loss.item(),sum(p.numel() for p in t.parameters())])
    torch.save(t.state_dict(),OUT/f'trust-{s}.pt')
    (OUT/f'trust-{s}.json').write_text(json.dumps(rows)+'\n')
    print(s,flush=True)
if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    with mp.get_context('fork').Pool(5) as pool:
        pool.map(fit,SEEDS)
