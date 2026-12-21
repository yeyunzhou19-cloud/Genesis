"""Post-hoc: extra depth versus stopping now, conditional on identical prior state."""
from policy import *
import math

@torch.inference_mode()
def run():
    rows=[]
    for seed in SEEDS:
        eng=Engine(seed)
        m=eng.m
        for doc,text in TEST.items():
            x,y=batches(text)
            for p in ('gain','confidence','random'):
                r=random_plan(len(x),seed)
                state=initial(m,len(x))
                stats=[]
                for i,h in enumerate(m.emb(x).unbind(1)):
                    z,first=m.cell(h,state)
                    logits=m.head(z)
                    final,state,plan=eng.step(p,m,h,state,r[:,i])
                    last=m.head(final)
                    actual=y[:,i]
                    def bits(a):
                        return F.cross_entropy(a,actual,reduction='none')/math.log(2)
                    stats.append(torch.stack([actual!=0,plan,bits(logits)-bits(last),logits.argmax(1)==actual,last.argmax(1)==actual],1))
                q=torch.cat(stats)
                for t in (2,4):
                    sub=q[(q[:,0]>0)&(q[:,1]==t)]
                    rows.append(dict(seed=seed,doc=doc,policy=p,ticks=t,n=len(sub),saved_bits=float(sub[:,2].sum()),
                                fixed=int(((sub[:,3]==0)&(sub[:,4]==1)).sum()),damaged=int(((sub[:,3]==1)&(sub[:,4]==0)).sum())))
    save('diagnostic.csv',rows)
    for doc in TEST:
        for p in ('gain','confidence','random'):
            g=[z for z in rows if z['doc']==doc and z['policy']==p]
            def tot(k):
                return sum(z[k] for z in g)
            print(doc,p,tot('n'),round(tot('saved_bits')/tot('n'),4),tot('fixed'),tot('damaged'))
if __name__=='__main__':
    run()
