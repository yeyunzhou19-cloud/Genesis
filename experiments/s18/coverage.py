"""Reconstruct the common sample stream, including overlaps and exact positions seen."""
from study18 import *
data,starts=windows()
g=torch.Generator().manual_seed(42042)
n=sum(len(BOOKS[k]) for k in TRAIN)
seen=torch.zeros(n,dtype=torch.bool)
h=hashlib.sha256()
with open(ROOT/'coverage.csv','w') as f:
    print('step,sampled,distinct,percent,digest',file=f)
    for i in range(1,STEPS+1):
        ix=starts[torch.randint(len(starts),(B,),generator=g)]
        h.update(ix.numpy().tobytes())
        seen[ix[:,None]+torch.arange(1,L+1)]=True
        if i in POINTS:
            count=int(seen.sum())
            print(i,i*B*L,count,round(100*count/n,5),h.hexdigest(),sep=',',file=f)
