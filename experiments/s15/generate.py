"""Greedy decoding with a rolling 16-character window and optional causal cache."""
from score import *
import argparse

@torch.inference_mode()
def generate(model,prompt,length,ticks,cache):
    seq=encode(prompt).tolist()
    if not seq:
        raise ValueError('empty prompt')
    text=[]
    for _ in range(length):
        x=torch.tensor([seq[-L:]])
        p=model(x,ticks)[0,-1].softmax(-1)
        if cache:
            history=memory(seq+[0])[-1]
            if history.sum()>0:
                p=.65*p+.35*history
        p[0]=0
        token=int(p.argmax())
        text.append(VOCAB[token])
        seq.append(token)
    return ''.join(text)

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('prompt')
    cli.add_argument('--model',choices=list(WIDTH),default='transformer')
    cli.add_argument('--seed',type=int,choices=SEEDS,default=42)
    cli.add_argument('--ticks',type=int,choices=(1,2,4),default=1)
    cli.add_argument('--length',type=int,default=48)
    cli.add_argument('--cache',action='store_true')
    args=cli.parse_args()
    if args.model=='transformer' and args.ticks!=1:
        cli.error('Transformer runs one pass')
    print(args.prompt+generate(load(args.model,args.seed),args.prompt,args.length,args.ticks,args.cache))
