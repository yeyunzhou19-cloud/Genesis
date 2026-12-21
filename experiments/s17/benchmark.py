"""One CPU thread, batch one. Count completed windows before a hard scoring cutoff."""
from policy import *
import random,time,statistics
DURATION=.50
REPS=3

@torch.inference_mode()
def run(seed):
    engine=Engine(seed)
    data=[batches(txt) for txt in TEST.values()]
    x,y=[torch.stack(parts,1).flatten(0,1) for parts in zip(*data)]
    plans=random_plan(len(x),seed)
    rows=[]
    for name in POLICIES:
        for i in range(5):
            engine.forward(name,x[i:i+1],plans[i:i+1])
    for rep in range(REPS):
        order=list(POLICIES)
        random.Random(1700+seed+rep).shuffle(order)
        for name in order:
            done=hits=known=0
            start=time.perf_counter()
            while True:
                i=(rep*200+done)%len(x)
                logits,_=engine.forward(name,x[i:i+1],plans[i:i+1])
                answer=logits.argmax(-1)
                if time.perf_counter()-start>DURATION:
                    break
                mask=y[i]!=0
                hits+=int(((answer==y[i])&mask).sum())
                known+=int(mask.sum())
                done+=1
            rows.append(dict(seed=seed,rep=rep,policy=name,seconds=DURATION,
                windows=done,positions=done*L,known=known,hits=hits))
    return rows

def aggregate(rows):
    out=[]
    for p in POLICIES:
        r=[a for a in rows if a['policy']==p]
        t=[a['positions']/a['seconds'] for a in r]
        out.append(dict(policy=p,median_positions_per_second=statistics.median(t),
            min_rate=min(t),max_rate=max(t),median_correct_in_budget=statistics.median(a['hits'] for a in r)))
    return out

if __name__=='__main__':
    rows=sum([run(s) for s in SEEDS],[])
    save('timing.csv',rows)
    save('timing-summary.csv',aggregate(rows))
