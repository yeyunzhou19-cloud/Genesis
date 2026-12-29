"""One local, text-only LoRA training arm per run. No network downloads."""
import argparse, hashlib, random
from pathlib import Path
import torch
from torch.nn import functional as F
from peft import LoraConfig, get_peft_model
from data import CORE, REV, MODEL, read, write, sha, require, approved

def weights(path):
    m=read(CORE/'gemma-4-31b/tools/hf_weight_manifest_it_842da379.json')
    require((m['model_id'],m['revision'])==(MODEL,REV),'wrong manifest')
    shards=[f for f in m['files'] if f['path'].endswith('.safetensors')]
    require(len(shards)==2 and {x.name for x in path.glob('*.safetensors')}=={f['path'] for f in shards},'shards')
    for f in m['files']:
        file=path/f['path']
        require(file.stat().st_size==f['size'],'file size mismatch '+f['path'])
        if f not in shards:
            raw=file.read_bytes()
            actual=(hashlib.sha256(raw).hexdigest() if f['lfs_sha256'] else
                    hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest())
            require(actual==(f['lfs_sha256'] or f['git_oid']),'metadata mismatch '+f['path'])
    for f in shards:
        with (path/f['path']).open('rb') as fd:
            require(hashlib.file_digest(fd,'sha256').hexdigest()==f['lfs_sha256'],'weight mismatch')

def adapt(base):
    cfg=LoraConfig(task_type='CAUSAL_LM',r=8,lora_alpha=16,lora_dropout=0.0,
                   target_modules=r'.*language_model\.layers\.\d+\.self_attn\.(q_proj|v_proj)$')
    return get_peft_model(base,cfg)

def encode(tok,q,a):
    user=[{'role':'user','content':q}]
    prefix=tok.apply_chat_template(user,tokenize=False,add_generation_prompt=True)
    whole=tok.apply_chat_template(user+[{'role':'assistant','content':a}],tokenize=False)
    ids=lambda s:tok.encode(s,add_special_tokens=False)
    p,x=ids(prefix),ids(whole)
    require(0<len(p)<len(x)<=4096 and x[:len(p)]==p,'length or template mismatch')
    return x,len(p)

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
    for phase in {'C':['sft'],'D':['dpo'],'E':['sft','dpo']}[arm]:
        pairs=[(enc(r['prompt'],r['chosen']),enc(r['prompt'],r['rejected']) if phase=='dpo' else None)
               for r in rows if phase=='sft' or r['rejected']]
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

if __name__=='__main__':
    from transformers import AutoTokenizer, Gemma4ForConditionalGeneration
    p=argparse.ArgumentParser()
    for name in ('base','candidates','votes','holdout','out'):
        p.add_argument(name,type=Path)
    p.add_argument('--arm',required=True,choices=list('CDE'))
    p.add_argument('--seed',type=int,default=43)
    p.add_argument('--budget',type=int,required=True)
    args=p.parse_args()
    require(args.budget>=8 and args.budget%8==0,'budget must be a positive multiple of 8')
    hold=read(args.holdout)
    require(hold and all(r['rubric'].strip() for r in hold),'blind set')
    rows=approved(read(args.candidates),read(args.votes),hold)
    require(not args.out.exists() and torch.cuda.is_available(),'need CUDA and fresh output')
    weights(args.base)
    torch.manual_seed(args.seed)
    tok=AutoTokenizer.from_pretrained(args.base,local_files_only=True)
    base=Gemma4ForConditionalGeneration.from_pretrained(args.base,local_files_only=True,dtype=torch.bfloat16,device_map={'':0})
    model=adapt(base)
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
    trace=fit(model,rows,lambda q,a:encode(tok,q,a),args.arm,seed=args.seed,budget=args.budget)
    args.out.mkdir(parents=True)
    model.save_pretrained(args.out)
    write(args.out/'training.json',dict(arm=args.arm,revision=REV,data=sha(rows),holdout=sha(hold),trace=trace,seed=args.seed,budget=args.budget,lr=2e-5))
