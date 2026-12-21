"""Post-hoc count control with exactly the sampled neural next-character targets."""
from evaluate16 import *

def paired(seed):
    table=defaultdict(Counter)
    g=torch.Generator().manual_seed(42000+seed)
    digest=hashlib.sha256()
    windows=encode(TRAIN).unfold(0,L+1,1)
    for _ in range(STEPS):
        idx=torch.randint(len(windows),(B,),generator=g)
        digest.update(idx.numpy().tobytes())
        for seq in windows[idx].tolist():
            for i in range(1,L+1):
                for n in range(min(i,5)+1):
                    key=tuple(seq[i-n:i])
                    if 0 not in key:
                        table[key][seq[i]]+=1
    assert sum(table[()].values())==STEPS*B*L
    for k,t,s in JOBS:
        if s==seed:
            assert digest.hexdigest()==json.loads((ROOT/'runs'/f'{k}-{t}-{s}.json').read_text())[-1]['sha']
    return table

if __name__=='__main__':
    rows=[]
    for seed in (42,43):
        table=paired(seed)
        for doc,txt in TEST.items():
            seq=encode(txt)
            # Limit the count model to the same prefix within each evaluation block.
            p=torch.cat([count_prob(seq[i:i+L+1].tolist(),table) for i in range(0,len(txt)-1,L)])
            known=seq[1:]!=0
            y=seq[1:]
            a=p[known].gather(1,y[known,None]).flatten().double()
            han=torch.tensor(['\u4e00'<=c<='\u9fff' for c in txt[1:]])&known
            correct=p.argmax(1)==y
            rows.append(dict(kind='paired_counts',ticks=1,seed=seed,step=STEPS,mode='off',doc=doc,
                n=int(known.sum()),hits=0,correct=int((known&correct).sum()),bits=float(-a.log2().sum()),
                han_n=int(han.sum()),han_correct=int((han&correct).sum())))
    save('matched.csv',rows)
    save('matched-summary.csv',summary(rows))
