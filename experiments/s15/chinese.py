"""Post-hoc test: Han targets, excluding verbatim 17-character training windows."""
from score import *

def selected(doc):
    seen={DOCS[d][i:i+17] for d in TRAIN for i in range(len(DOCS[d])-16)}
    text=DOCS[doc]
    return torch.tensor([i>=16 and '\u4e00'<=text[i]<='\u9fff' and text[i] in ID
                         and text[i-16:i+1] not in seen for i in range(1,len(text))])

@torch.inference_mode()
def run():
    rows=[]
    counts=count_model()
    for doc in TEST:
        sel=selected(doc)
        seq=encode(DOCS[doc])
        src=seq[:-1]
        target=seq[1:][sel]
        y=[0]+target.tolist()
        chunks=F.pad(src,(0,(-len(src))%L)).view(-1,L)
        cache=memory(seq.tolist())[sel]
        for k,s in [('counts',0)]+[(k,s) for s in SEEDS for k in WIDTH]:
            if k=='counts':
                p=count_prob(seq.tolist(),counts)[sel]
            else:
                model=load(k,s)
                logits=torch.cat([model(x) for x in chunks.split(32)])
                p=logits.flatten(0,1)[:len(src)][sel].softmax(-1)
            rows+=measure(k,s,1,doc,y,p,cache)
    write('chinese.csv',rows)
    write('chinese-summary.csv',summary(rows))
    print('Han targets',sum(int(selected(i).sum()) for i in TEST))

if __name__=='__main__':
    run()
