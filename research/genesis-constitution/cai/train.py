"""One local, text-only LoRA training arm per run. No network downloads."""
import argparse, random
from pathlib import Path
import torch
from torch.nn import functional as F
from holdout_review import prepare, reconcile
from data import CORE, REV, MODEL, read, write, sha, require, approved, encode, conversation

from base_route import weights, FORMAT

def adapt(base):
    from peft import LoraConfig, get_peft_model
    cfg=LoraConfig(task_type='CAUSAL_LM',r=8,lora_alpha=16,lora_dropout=0.0,
                   target_modules=r'.*language_model\.layers\.\d+\.self_attn\.(q_proj|v_proj)$')
    return get_peft_model(base,cfg)

def logprob(model,example):
    ids,start=example
    x=torch.tensor([ids],device=next(model.parameters()).device)
    logits=model(input_ids=x,use_cache=False,logits_to_keep=x.size(1)-start+1).logits
    pred=logits[0,-(x.size(1)-start+1):-1].float()
    return -F.cross_entropy(pred,x[0,start:],reduction='none')

def fit(model,rows,enc,arm,lr=2e-5,seed=43,budget=None):
    require(arm in ('C','D','E'),'invalid arm')
    params=[p for p in model.parameters() if p.requires_grad]
    model.train()
    trace=[]
    require(params,'no trainable parameters')
    require(budget is None or (type(budget) is int and budget>=8 and budget%8==0),'invalid budget')
    if arm in ('D','E'):
        needed = 1 if budget is None else budget//(8 if arm=='E' else 4)
        require(sum(bool(r.get('rejected')) for r in rows)>=needed,'insufficient preference pairs')
    for phase in {'C':['sft'],'D':['dpo'],'E':['sft','dpo']}[arm]:
        pairs=[]
        for r in rows:
            if phase=='dpo' and not r['rejected']:
                continue
            context=conversation(r) if r.get('history') else r['prompt']
            chosen=enc(context,r['chosen'])
            rejected=enc(context,r['rejected']) if phase=='dpo' else None
            pairs.append((chosen,rejected))
        require(pairs,'empty training stage')
        random.Random(seed).shuffle(pairs)
        if budget is not None:
            # SFT takes one policy sequence per step; DPO uses two policy and two reference sequences.
            allocated=budget//2 if arm=='E' else budget
            count=allocated//(4 if phase=='dpo' else 1)
            require(count>0 and count<=len(pairs),'insufficient unique samples for budget')
            pairs=pairs[:count]
        if phase=='dpo':
            model.eval()
            with torch.no_grad():
                refs=[float(logprob(model,a).sum()-logprob(model,b).sum()) for a,b in pairs]
            model.train()
        opt=torch.optim.AdamW(params,lr=lr,weight_decay=0)
        losses=[]
        for i,(a,b) in enumerate(pairs):
            opt.zero_grad(set_to_none=True)
            if phase=='sft':
                loss=-logprob(model,a).mean()
            else:
                margin=logprob(model,a).sum()-logprob(model,b).sum()
                loss=-F.logsigmoid(0.1*(margin-refs[i]))
            require(torch.isfinite(loss).item(),'nonfinite loss')
            loss.backward()
            torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True)
            opt.step()
            losses.append(loss.item())
        trace.append(dict(phase=phase,steps=len(losses),policy_tokens=sum(len(a[0])+(len(b[0]) if b else 0) for a,b in pairs),reference_tokens=sum(len(a[0])+len(b[0]) for a,b in pairs if b),mean_loss=sum(losses)/len(losses)))
    return trace

def checked_holdout(hold, reviews):
    blocked=reconcile(prepare(hold),*reviews)
    require(not blocked,'unresolved holdout reviews')
    return sha(reviews)


if __name__=='__main__':
    from transformers import AutoTokenizer, Gemma4ForConditionalGeneration
    p=argparse.ArgumentParser()
    for name in ('base','candidates','votes','holdout','out'):
        p.add_argument(name,type=Path)
    p.add_argument('--reviews',nargs=2,type=Path,required=True)
    p.add_argument('--arm',required=True,choices=list('CDE'))
    p.add_argument('--seed',type=int,default=43)
    p.add_argument('--budget',type=int,required=True)
    args=p.parse_args()
    require(args.budget>=8 and args.budget%8==0,'budget must be a positive multiple of 8')
    hold=read(args.holdout)
    require(hold and all(r['rubric'].strip() for r in hold),'blind set')
    review_hash=checked_holdout(hold,[read(p) for p in args.reviews])
    rows=approved(read(args.candidates),read(args.votes),hold)
    require(not args.out.exists() and torch.cuda.is_available(),'need CUDA and fresh output')
    weights(args.base,CORE)
    torch.manual_seed(args.seed)
    tok=AutoTokenizer.from_pretrained(args.base,local_files_only=True)
    base=Gemma4ForConditionalGeneration.from_pretrained(args.base,local_files_only=True,dtype=torch.bfloat16,device_map={'':0})
    model=adapt(base)
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
    trace=fit(model,rows,lambda q,a:encode(tok,q,a),args.arm,seed=args.seed,budget=args.budget)
    args.out.mkdir(parents=True)
    model.save_pretrained(args.out)
    write(args.out/'training.json',dict(arm=args.arm,model=MODEL,format=FORMAT,revision=REV,data=sha(rows),holdout=sha(hold),holdout_reviews=review_hash,trace=trace,seed=args.seed,budget=args.budget,lr=2e-5))
