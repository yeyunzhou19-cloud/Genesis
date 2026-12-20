"""Selective review in a simulated 32-record store. Targets are isolated from decisions."""
import sys,json
from pathlib import Path
from typing import NamedTuple
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'s8'))
from streams import torch,nn,mp,SEEDS,codes,write
N=32
OUT=ROOT/'runs'
CASES=('standard','stable','shift','stale','bad_history','copied','inverted','mixed')
class State(NamedTuple):
    answer: torch.Tensor
    votes: torch.Tensor
    confidence: torch.Tensor
    inputs: torch.Tensor
    tie: torch.Tensor
class Reports(NamedTuple):
    values: torch.Tensor
    history: torch.Tensor
class Target(NamedTuple):
    old: torch.Tensor
    current: torch.Tensor

def generate(seed,b,case,table):
    assert case in CASES
    g=torch.Generator().manual_seed(seed)
    def u(*shape):
        return torch.rand((b,*shape),generator=g)
    def flag(name,chance):
        if case=='mixed':
            return u(1)<chance
        return torch.full((b,1),case==name)
    # One bank is a topic. Old sources share a reliability profile within a topic.
    p=torch.tensor([.95,.55,.55])[u(3).argsort(1)]
    past=u(3,8)<p[:,:,None]
    shifted=u(1)<(.0 if case=='stable' else 1. if case=='shift' else .5)
    rates=torch.where(shifted,p.roll(1,1),p)
    old=u(N)<.5
    votes=old[:,:,None]^(u(N,3)>=rates[:,None])
    age=u(N)
    change=u(N)<(age*(.8 if case=='stale' else .24))
    current=old^change
    w=table[codes(past)].softmax(-1)
    score=(w[:,None]*(2*votes.float()-1)).sum(-1)
    answer=score>0
    assert score.abs().max()<=1.000001
    margin=score.abs().clamp_max(1)
    agrees=(votes==answer[:,:,None]).float()
    # Leave the target item out when estimating cross-source agreement over the bank.
    pair=(votes==votes.roll(1,-1)).float()
    cross=(pair.sum(1,keepdim=True)-pair)/(N-1)
    indices=w.argsort(dim=-1,descending=True)[:,None].expand(-1,N,-1)
    source_agreement=(cross+cross.roll(-1,-1))/2
    features=torch.cat([margin[:,:,None],age[:,:,None],agrees.mean(-1,keepdim=True),
                        agrees.gather(2,indices),source_agreement.gather(2,indices),
                        w[:,None].expand(-1,N,-1).gather(2,indices)],-1)
    state=State(answer,votes,margin,features,u(N))
    # Candidate reports are generated for paired counterfactuals; policies can read only selected rows.
    rp=torch.tensor([.90,.80,.70])[u(3).argsort(1)]
    hist=u(3,8)<rp[:,:,None]
    reports=current[:,:,None]^(u(N,3)>=rp[:,None])
    bad=flag('bad_history',.2)
    corrupted=u(3,8)<.4
    hist=hist^(bad[:,:,None]&corrupted)
    copied=flag('copied',.2)
    common=current^(u(N)<.30)
    reports=torch.where(copied[:,:,None],common[:,:,None],reports)
    inverted=flag('inverted',.10)
    reports=reports^inverted[:,:,None]
    return state,Reports(reports,hist.float().mean(-1)),Target(old,current)

def net(d):
    return nn.Sequential(nn.Linear(d,32),nn.SiLU(),nn.Linear(32,16),nn.SiLU(),nn.Linear(16,1))
def risk(model,x):
    return model(x).squeeze(-1).sigmoid()
def gather(x,idx):
    return x[torch.arange(x.shape[0])[:,None],idx]

def rank(st,model,policy,count):
    if policy=='random':
        q=st.tie
    elif policy=='margin':
        q=-st.confidence
    elif policy=='age':
        q=st.inputs[:,:,1]
    elif policy=='learned':
        q=risk(model,st.inputs)
    else:
        raise ValueError(policy)
    return (q+st.tie*1e-6).topk(count).indices

def read_selected(st,reports,idx):
    old=gather(st.answer,idx)
    obs=gather(reports.values,idx)
    mismatch=(obs!=old[:,:,None]).float()
    h=reports.history[:,None].expand_as(mismatch)
    order=h.argsort(-1,descending=True)
    x=torch.cat([gather(st.inputs,idx),mismatch.gather(2,order),h.gather(2,order)],-1)
    return x, mismatch.sum(-1)>=2

def table(s):
    return torch.load(ROOT.parent/'s8'/'runs'/f'table-{s}.pt',weights_only=True)

def train(s):
    torch.manual_seed(s)
    models=[net(12),net(18),net(18)]
    opt=torch.optim.AdamW([p for m in models for p in m.parameters()],lr=.004)
    tab=table(s)
    losslog=[]
    for step in range(500):
        losses=[]
        for i,case in enumerate(('standard','mixed')):
            st,review,target=generate(500000+s*2000+step*2+i,24,case,tab)
            idx=torch.arange(N).expand(24,-1)
            x,_=read_selected(st,review,idx)
            wrong=(target.current!=st.answer).float()
            if not i:
                losses.append(nn.functional.binary_cross_entropy_with_logits(models[0](st.inputs).squeeze(-1),wrong))
            losses.append(nn.functional.binary_cross_entropy_with_logits(models[1+i](x).squeeze(-1),wrong))
        opt.zero_grad()
        sum(losses).backward()
        nn.utils.clip_grad_norm_([p for m in models for p in m.parameters()],1.,error_if_nonfinite=True)
        opt.step()
        if step in (0,99,249,499):
            losslog.append([step+1,*[v.item() for v in losses]])
    torch.save([m.state_dict() for m in models],OUT/f'models-{s}.pt')
    (OUT/f'loss-{s}.json').write_text(json.dumps(losslog)+'\n')
    print(s,flush=True)

def load(s):
    models=[net(12),net(18),net(18)]
    for m,state in zip(models,torch.load(OUT/f'models-{s}.pt',weights_only=True),strict=True):
        m.load_state_dict(state)
        m.eval()
    return models

if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    with mp.get_context('fork').Pool(5) as pool:
        pool.map(train,SEEDS)
