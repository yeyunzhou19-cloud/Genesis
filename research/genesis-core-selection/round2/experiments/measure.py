import json, sys
from datasets import Dataset
from transformers import AutoModelForCausalLM, AutoTokenizer
from trl import SFTConfig, SFTTrainer
G='/workspace/genesis/research/genesis-core-selection/round2/datasets/groups'
tok=AutoTokenizer.from_pretrained('models/SmolLM2-135M-Instruct')
if tok.pad_token is None: tok.pad_token=tok.eos_token
out={}
for g in 'ABCDEF':
    rows=[json.loads(l) for l in open(f'{G}/group_{g}.jsonl')]
    recs=[{"prompt":[{"role":"system","content":r["system"]},{"role":"user","content":r["input"]}],"completion":[{"role":"assistant","content":r["completion"]}]} for r in rows]
    m=AutoModelForCausalLM.from_pretrained('models/SmolLM2-135M-Instruct')
    tr=SFTTrainer(model=m,args=SFTConfig(output_dir='/tmp/probe_'+g,per_device_train_batch_size=8,max_length=512,completion_only_loss=True,report_to=[],use_cpu=True),train_dataset=Dataset.from_list(recs),processing_class=tok)
    nonpad=padded=comp=0
    dl=tr.get_train_dataloader()
    for b in dl:
        nonpad+=int(b['attention_mask'].sum()); padded+=int(b['attention_mask'].numel()); comp+=int((b['labels']!=-100).sum())
    out[g]={"rows":len(rows),"nonpad_per_epoch":nonpad,"completion_per_epoch":comp,"padded_per_epoch":padded,"steps_per_epoch":len(dl)}
    print(g,out[g],flush=True)
json.dump(out,open('round2/token_measure.json','w'),indent=1)
