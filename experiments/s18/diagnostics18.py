"""Post-hoc checks. Vocabulary restriction is only an evaluation intervention."""
from evaluate18 import *


@torch.inference_mode()
def diagnostic(k,step=5000):
    net=load(k,step)
    data=[]
    for book in TEST:
        sample=fragments(book,128)
        x,y=sample[:,:-1],sample[:,1:]
        logits=torch.cat([net(z) for z in x.split(16)])
        raw=logits.argmax(-1)
        valid=y!=0
        han=torch.tensor([len(c)==1 and '\u4e00'<=c<='\u9fff' for c in vocab])[y]
        logits[:,:,0]=-torch.inf
        restricted=logits.argmax(-1)
        def pct(hit,mask):
            return round(100*int((hit&mask).sum())/int(mask.sum()),4)
        data.append(dict(kind=k,step=step,book=book,coverage=round(float(valid.float().mean())*100,4),
                         top1=pct(raw==y,valid),restricted_top1=pct(restricted==y,valid),
                         han=pct(raw==y,han),restricted_han=pct(restricted==y,han),
                         restricted_top5=pct((logits.topk(5).indices==y[:,:,None]).any(-1),valid),
                         all_positions=round(100*int(((raw==y)&valid).sum())/valid.numel(),4)))
    return data

def paired(rows):
    # Paired differences between the same 128 evaluation fragments per book.
    result=[]
    for book in TEST:
        sub=[r for r in rows if int(r['book'])==book]
        def get(k,step):
            return {int(r['fragment']):r for r in sub if r['kind']==k and int(r['step'])==step}
        pairs=[(k,5000,k,128) for k in ALL]+[('ctm',5000,k,5000) for k in ('ctm12','gru','transformer','cmm')]
        for a,i,b,j in pairs:
            x,y=get(a,i),get(b,j)
            assert x.keys()==y.keys() and len(x)==128
            for key,num in [('known','correct'),('han','han_correct')]:
                counts=torch.tensor([int(x[t][key]) for t in sorted(x)],dtype=torch.float64)
                assert all(x[t][key]==y[t][key] for t in x)
                diff=torch.tensor([int(x[t][num])-int(y[t][num]) for t in sorted(x)],dtype=torch.float64)
                d=diff.sum()/counts.sum()
                margin=1.96*(diff-counts*d).std()/math.sqrt(len(diff))/counts.mean()
                result.append(dict(book=book,a=a,step_a=i,b=b,step_b=j,scope=key,
                              delta=round(100*d.item(),4),lo=round(100*(d-margin).item(),4),hi=round(100*(d+margin).item(),4)))
    return result

@torch.inference_mode()
def generate(k,step):
    m=load(k,step)
    out=[]
    prompts=['行者道：「','玄德曰：「','卻說當日，','只見那人','忽聽得','話說天下','那人笑道：','且聽下回']
    for text in prompts:
        seq=encode(text).tolist()
        generated=[]
        state=None
        for j in range(48):
            x=torch.tensor([seq])
            if k in ('ctm','ctm12','cmm'):
                if state is None:
                    state=m.cell.initialize_state()
                for index in (range(len(seq)) if j==0 else [len(seq)-1]):
                    if k=='ctm12' and index%12==0:
                        state=m.cell.initialize_state()
                    z,state=m.cell(m.emb(x[:,index]),state)
                pred=m.head(z)[0]
            elif k=='gru':
                z,state=m.core(m.emb(x if j==0 else x[:,-1:]),state)
                pred=m.head(z)[0,-1]
            else:
                pred=m(F.pad(x,(0,L-len(seq))))[0,len(seq)-1]
            top=pred[1:].argmax().item()+1
            generated.append(top)
            seq.append(top)
        grams=[tuple(generated[i:i+4]) for i in range(len(generated)-3)]
        out.append(dict(kind=k,step=step,prompt=text,text=''.join(vocab[i] for i in generated),
                   repeat_pct=round(100*(1-len(set(grams))/len(grams)),3)))
    return out

if __name__=='__main__':
    write('vocab.csv',[r for k in ALL for step in (128,5000) for r in diagnostic(k,step)])
    write('paired.csv',paired(read('fragments.csv')))
    write('samples.csv',[r for k in ALL for step in (128,5000) for r in generate(k,step)])
