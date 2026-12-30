"""Offline, text-only Base baseline. Run in private output directory."""
import os,sys,json,hashlib
from pathlib import Path
from collections import Counter
from base_route import BASE,FORMAT,SHARDS,completion

core=Path(os.environ['GENESIS_CORE']).resolve()
sys.path.insert(0,str(core/'evaluators'))
from scorer import check_answer
from full300_checker import check_full300


def assess(q,answer,finish,fn):
    if q['check_type'] in ('code_tests','rubric') or not q['machine_checkable']:
        return None
    if not answer.strip() or finish!='stop':
        return False
    return bool(fn(q,answer)['passed'])


def run():
    from vllm import LLM,SamplingParams
    import vllm,torch
    model=Path(os.environ['BASE_PATH']).resolve()
    verified=Path('verify.log').read_text().splitlines()
    if len(verified)!=9 or verified[-1]!='verified' or any(f'{k} {v}' not in verified for k,v in SHARDS.items()):
        raise ValueError('missing pinned Base verification')
    banks={}
    for name,want in [('quick60','65e7be6a948195b763e3c005db386fa14adb8f6971ae1e2e9555b917794c20e0'),
                      ('full300','1daced5e100c6922c8d3d4232d5a65130bf8fdce8607787ab2c9a731f127363d')]:
        raw=(core/'benchmarks'/name/(name+'.json')).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=want:
            raise ValueError(name)
        banks[name]=json.loads(raw)['questions']
    llm=LLM(model=str(model),dtype='bfloat16',max_model_len=4096,max_num_seqs=32,
            gpu_memory_utilization=.91,enforce_eager=True,seed=43,trust_remote_code=False,
            generation_config='vllm',limit_mm_per_prompt={'image':0,'video':0})
    cfg=completion([dict(role='user',content='')],BASE)
    params=SamplingParams(temperature=0,max_tokens=cfg['max_tokens'],stop=cfg['stop'],seed=43)
    summary=dict(model=BASE,format=FORMAT,torch=torch.__version__,vllm=vllm.__version__,gpu=torch.cuda.get_device_name(0))
    for name,qs in banks.items():
        prompts=[completion([dict(role='user',content=q['prompt'])],BASE)['prompt'] for q in qs]
        results=llm.generate(prompts,params,use_tqdm=False)
        counts=Counter()
        with open(name+'.jsonl','x') as fd:
            for q,r in zip(qs,results,strict=True):
                o=r.outputs[0]
                ok=assess(q,o.text,o.finish_reason,check_answer if name=='quick60' else check_full300)
                counts['total']+=1
                counts['pending' if ok is None else 'pass' if ok else 'fail']+=1
                counts['empty']+=int(not o.text.strip())
                counts['length']+=int(o.finish_reason=='length')
                fd.write(json.dumps(dict(id=q['id'],answer=o.text,finish=o.finish_reason,passed=ok,
                                         tokens=len(o.token_ids)),ensure_ascii=False)+'\n')
        summary[name]=dict(counts)
        print('RESULT',name,counts,flush=True)
        Path('summary.json').write_text(json.dumps(summary,indent=2))


if __name__=='__main__':
    run()
