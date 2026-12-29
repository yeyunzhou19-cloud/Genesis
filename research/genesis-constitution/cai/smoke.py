"""Tiny random Gemma4. Execution checks only. No benchmark responses."""
import json, torch
from transformers import Gemma4TextConfig,Gemma4Config,Gemma4ForConditionalGeneration
from train import adapt,fit,logprob
from data import ROOT,read,require,ARMS,suites
torch.set_num_threads(1)
def toy(q,a):
    p=[2]+[b+3 for b in q.encode()]
    return p+[b+3 for b in a.encode()]+[1],len(p)
def run():
    rows=[dict(prompt=r['prompt'],chosen=r['revision'],rejected=r['draft'] if r['draft']!=r['revision'] else None)
          for r in read(ROOT/'cai_examples.json')]
    rows.extend([dict(prompt='只输出数字一',chosen='1',rejected='一'),
                 dict(prompt='只输出数字二',chosen='2',rejected='二')])
    result={}
    for arm in ARMS:
        torch.manual_seed(43)
        cfg=Gemma4TextConfig(vocab_size=260,hidden_size=32,intermediate_size=64,num_hidden_layers=2,
            num_attention_heads=2,num_key_value_heads=1,head_dim=16,global_head_dim=16,
            hidden_size_per_layer_input=0,layer_types=['sliding_attention','full_attention'])
        model=adapt(Gemma4ForConditionalGeneration(Gemma4Config(text_config=cfg)))
        original={k:v.detach().clone() for k,v in model.named_parameters()}
        if arm in 'AB':
            msg=(ROOT/'full/runtime.zh.txt').read_text() if arm=='B' else ''
            with torch.no_grad():
                require(torch.isfinite(logprob(model,toy(msg+'时间','15:30'))).all(),'forward')
            trace=[]
        else:
            trace=fit(model,rows,toy,arm,lr=.001,budget=8)
            expected={'C':[8],'D':[2],'E':[4,1]}
            require([p['steps'] for p in trace]==expected[arm],'budget')
        delta=[k for k,v in model.named_parameters() if not torch.equal(v,original[k])]
        require(all('lora_' in k for k in delta) and bool(delta)==(arm in 'CDE'),'unexpected update')
        result[arm]=dict(phases=trace,changed_adapter_tensors=len(delta))
    print(json.dumps(dict(scope='synthetic random tiny Gemma4 CPU smoke only',torch=torch.__version__,
        suites={k:len(v) for k,v in suites().items()},arms=result),indent=2))
if __name__=='__main__':
    run()
