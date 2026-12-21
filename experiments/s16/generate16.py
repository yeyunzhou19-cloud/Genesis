"""Greedy continuation with a trained S16 model and optional exact suffix memory."""
import argparse
from evaluate16 import load,tag,STEPS,WIDTH,encode,L,F,torch,VOCAB
from memory16 import contexts,TextMemory

@torch.inference_mode()
def generate(prompt,kind,ticks,seed,length,history=False):
    net=load(tag(kind,ticks,seed,STEPS))
    seq=encode(prompt).tolist()
    if not seq:
        raise ValueError('nonempty prompt required')
    mem=TextMemory(len(seq)+length,'clean')
    for i in range(1,len(seq)):
        mem.observe(i,list(contexts(seq,i)),seq[i],seq[i])
    for _ in range(length):
        x=torch.tensor([seq[-L:]])
        p=net(F.pad(x,(0,L-x.size(1))),ticks)[0,x.size(1)-1].softmax(0)
        keys=list(contexts(seq,len(seq)))
        hist=mem.read(keys)
        if history and hist:
            p.mul_(.65)
            for c,n in hist.items():
                p[c]+=.35*n/sum(hist.values())
        p[0]=0
        ch=int(p.argmax())
        mem.observe(len(seq),keys,ch,ch)
        seq.append(ch)
    return prompt+''.join(VOCAB[i] for i in seq[len(prompt):])

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('prompt')
    cli.add_argument('--kind',choices=list(WIDTH),default='ctm')
    cli.add_argument('--ticks',type=int,choices=(1,2,4),default=1)
    cli.add_argument('--seed',type=int,choices=(42,43),default=42)
    cli.add_argument('--length',type=int,default=32)
    cli.add_argument('--history',action='store_true')
    a=cli.parse_args()
    if a.kind=='transformer' and a.ticks!=1:
        cli.error('Transformer has a one-pass checkpoint only')
    print(generate(a.prompt,a.kind,a.ticks,a.seed,a.length,a.history))
