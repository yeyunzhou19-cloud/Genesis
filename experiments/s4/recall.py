"""Evaluate all unseen permutations. Test fixed training delay and longer delays."""
from memory import Memory,examples,OUT,JOBS,torch,csv,json
from collections import defaultdict

def verify():
    starts,streams={},{}
    for k,s,order in JOBS:
        path=OUT/f'{k}-{s}-{order}.jsonl'
        records=[json.loads(line) for line in path.read_text().splitlines()]
        assert [r['step'] for r in records]==[1,100,400,500,800]
        key=(s,'ctm' if k=='wide' else 'cmm')
        assert starts.setdefault(key,records[0]['init'])==records[0]['init']
        assert streams.setdefault(s,records[-1]['samples'])==records[-1]['samples']
    for delay in (1,4,8):
        (x,y),(q,a)=examples(True,delay)
        assert (x[:,4:-1]==0).all() and (q[:,4:-1]==0).all()
        assert (y.sum(1)==2).sum()==48
        assert torch.unique(q.flatten(1),dim=0).size(0)==512
        seen=examples(False,delay)[0][0]
        assert torch.unique(torch.cat([x,seen]).flatten(1),dim=0).size(0)==384
        assert torch.equal(q[:,0:4,4],x[:,0:4,4].repeat_interleave(4,0))
        # Independent label reconstruction by matching query and key.
        found=(q[:,:4,:4]*q[:,None,-1,:4]).sum(-1)
        assert torch.equal((found*q[:,:4,4]).sum(1)>0,a.bool())

@torch.no_grad()
def evaluate(job):
    k,s,order=job
    m=Memory(k,s)
    m.eval()
    rows=[]
    for step in ([400,800] if order=='ab' else [800]):
        m.load_state_dict(torch.load(OUT/f'{k}-{s}-{order}-{step}.pt',map_location='cpu',weights_only=True))
        for d in (1,4,8):
            (x,y),(q,a)=examples(True,d)
            logits=m(x)
            answers=m(q)
            assert torch.isfinite(logits).all() and torch.isfinite(answers).all()
            copy=logits.argmax(-1)==y
            recall=(answers[:,0].argmax(-1)==a).reshape(-1,4)
            balanced=y.sum(1)==2
            rows.append(dict(kind=k,seed=s,order=order,updates=step,delay=d,
                       params=sum(p.numel() for p in m.parameters()),
                       copy_bits=int(copy.sum()),copy_exact=int(copy.all(1).sum()),
                       query=int(recall.sum()),balanced=int(recall[balanced].sum()),
                       all_keys=int(recall.all(1).sum())))
    return rows

if __name__=='__main__':
    verify()
    rows=sum(map(evaluate,JOBS),[])
    assert len(rows)==135
    with open('memory.csv','w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
