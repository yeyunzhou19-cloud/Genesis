"""Greedy continuation. Score repeats on generated characters only."""
from policy import *
import statistics
SIZE=72

def repetition(seq):
    grams=[tuple(seq[i:i+4]) for i in range(len(seq)-3)]
    period=next((n for n in range(1,13) if seq[-n:]*4==seq[-4*n:]),0)
    return round(100*(1-len(set(grams))/len(grams)),5),period

@torch.inference_mode()
def run(seed):
    engine=Engine(seed)
    rows=[]
    for p in POLICIES:
        for doc,text in TEST.items():
            prompts=[text[i:i+L] for i in (0,1200,2400,3600)]
            batch=torch.stack([encode(s) for s in prompts])
            results=[]
            for i in range(SIZE):
                logits,_=engine.forward(p,batch,random_plan(len(batch),seed*100+i))
                logits[:,-1,0]=-torch.inf
                out=logits[:,-1].argmax(1)
                results.append(out)
                batch=torch.cat([batch[:,1:],out[:,None]],1)
            for j,seq in enumerate(torch.stack(results,1).tolist()):
                repeat,period=repetition(seq)
                rows.append(dict(seed=seed,policy=p,doc=doc,start=1200*j,prompt=prompts[j],
                                 text=''.join(VOCAB[c] for c in seq),repeat_pct=repeat,period=period))
    return rows

def aggregate(rows):
    out=[]
    for p in POLICIES:
        group=[r for r in rows if r['policy']==p]
        out.append(dict(policy=p,n=len(group),mean_repeat_pct=round(statistics.mean(r['repeat_pct'] for r in group),3),
                         ending_loop=sum(r['period']>0 for r in group)))
    return out
if __name__=='__main__':
    with get_context('fork').Pool(2) as pool:
        results=sum(pool.map(run,SEEDS),[])
    save('continuations.csv',results)
    save('repeat-summary.csv',aggregate(results))
