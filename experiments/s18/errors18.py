"""Post-hoc CTM error attribution by target frequency rank (primary seed)."""
from evaluate18 import *

@torch.inference_mode()
def breakdown(step):
    m=load('ctm',step)
    batch=torch.cat([fragments(doc,128) for doc in TEST])
    y=batch[:,1:]
    pred=torch.cat([m(z).argmax(-1) for z in batch[:,:-1].split(16)])
    han=torch.tensor([len(c)==1 and '\u4e00'<=c<='\u9fff' for c in vocab])[y]
    masks={'non_han':(y!=0)&~han,'han_1_100':han&(y<=100),
           'han_101_500':han&(y>100)&(y<=500),'han_501_1999':han&(y>500)}
    assert torch.equal(sum(mask.long() for mask in masks.values()),(y!=0).long())
    rows=[]
    for name,mask in masks.items():
        def n(condition):
            return int((mask&condition).sum())
        correct=n(pred==y)
        size=int(mask.sum())
        rows.append(dict(step=step,group=name,targets=size,correct=correct,
            accuracy=round(100*correct/size,4),comma_errors=n((pred==ids['，'])&(pred!=y)),
            unknown_errors=n(pred==0)))
    return rows

if __name__=='__main__':
    write('errors.csv',[row for step in MILESTONES for row in breakdown(step)])
