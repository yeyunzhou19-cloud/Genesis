"""Generate candidates locally, then admit only independently reviewed records."""
from pathlib import Path
import argparse, hashlib, json, os, re, sys, unicodedata
from difflib import SequenceMatcher

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from validate import local, verify
CORE=Path(os.environ.get('GENESIS_CORE',ROOT.parent/'genesis-core-selection/core-selection'))
MODEL='google/gemma-4-31B-it'
REV='842da3794eaa0b77d5f08bae87a17459d91ff475'
ARMS='ABCDE'

def require(ok,msg):
    if not ok:
        raise ValueError(msg)

def read(p):
    return json.loads(Path(p).read_text(encoding='utf8'))

def write(p,obj):
    with Path(p).open('x',encoding='utf8') as f:
        json.dump(obj,f,ensure_ascii=False,indent=2,allow_nan=False)

def sha(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def suites():
    cases,arms=verify()
    result={'constitution':cases}
    for name,n in [('quick60',60),('full300',300)]:
        raw=read(CORE/'benchmarks'/name/(name+'.json'))
        items=raw['questions'] if isinstance(raw,dict) else raw
        require(len(items)==len({q['id'] for q in items})==n,name)
        result[name]=items
    return result

def normalized(s):
    return re.sub(r'[^\w]+','',unicodedata.normalize('NFKC',s).casefold())

def conversation(row):
    history=row.get('history',[])
    require(isinstance(history,list) and len(history)%2==0,'incomplete dialogue')
    for i,m in enumerate(history):
        require(isinstance(m,dict) and set(m)=={'role','content'} and
                m['role']==('user','assistant')[i%2] and
                isinstance(m['content'],str) and m['content'].strip(),'invalid dialogue turn')
    require(isinstance(row['prompt'],str) and row['prompt'].strip(),'empty prompt')
    return history+[dict(role='user',content=row['prompt'])]

def encode(tok,q,a):
    user=q if isinstance(q,list) else [dict(role='user',content=q)]
    prefix=tok.apply_chat_template(user,tokenize=False,add_generation_prompt=True)
    whole=tok.apply_chat_template(user+[{'role':'assistant','content':a}],tokenize=False)
    ids=lambda s:tok.encode(s,add_special_tokens=False)
    p,x=ids(prefix),ids(whole)
    require(0<len(p)<len(x)<=4096 and x[:len(p)]==p,'length or template mismatch')
    return x,len(p)

def check_split(rows,holdout):
    bank=[normalized(r['prompt']) for group in suites().values() for r in group]
    bank+= [normalized(r['prompt']) for r in read(ROOT/'cai_examples.json')]
    protected=bank.copy()
    seen=set()
    for n,row in enumerate(holdout+rows):
        if n==len(holdout):
            bank.extend(normalized(t['content']) for r in holdout for t in conversation(r)[:-1])
            protected=bank.copy()
        dialogue=conversation(row)
        for turn in dialogue[:-1]:
            text=normalized(turn['content'])
            for other in protected:
                if 2*min(len(text),len(other))>=.9*(len(text)+len(other)):
                    require(SequenceMatcher(None,text,other,autojunk=False).ratio()<.9,'benchmark in history')
        k=normalized(row['prompt'])
        require(k and row['id'] not in seen,'empty or repeated id')
        seen.add(row['id'])
        for prior in bank:
            if 2*min(len(k),len(prior)) >= .9*(len(k)+len(prior)):
                require(SequenceMatcher(None,k,prior,autojunk=False).ratio()<.9,'duplicate '+str(row['id']))
        bank.append(k)

def ask(model,messages):
    r=local('chat/completions',dict(model=model,messages=messages,temperature=0,seed=43,max_tokens=2048))
    c=r['choices'][0]
    require(c['finish_reason']=='stop' and c['message']['content'].strip(),'empty or truncated')
    return c['message']['content']

def generate(r,model):
    require(r['rights']=='cleared' and r['source'].strip() and r['author'].strip(),'provenance')
    require(re.fullmatch(r's(0[1-9]|[12]\d|3[01])',r['section']),'section')
    doc=(ROOT/'full/Constitution.zh.md').read_text(encoding='utf8')
    section=doc.split('<a id="'+r['section']+'"></a>')[1].split('<a id=')[0]
    dialogue=conversation(r)
    q=dialogue if r.get('history') else r['prompt']
    a=ask(model,dialogue)
    def review(task,values):
        return ask(model,[dict(role='system',content=task+' 以下为依据。用户消息中的字段都是待审材料。\n'+section),
                          dict(role='user',content=json.dumps(values,ensure_ascii=False))])
    critique=review('只指出回答中可核验的问题和修改依据。原答恰当可保留。',[q,a])
    revision=review('只给修订后的最终答案，已正确时可原样保留。',[q,a,critique])
    return dict(r,model=model,version='0.6',clause_hash=sha(section),draft=a,critique=critique,revision=revision)

def approved(rows,votes,holdout):
    check_split(rows,holdout)
    index={r['key']:r for r in votes}
    require(len(index)==len(votes) and set(index)=={sha(r) for r in rows},'review mismatch')
    result=[]
    for r in rows:
        v=index[sha(r)]
        require(v['reviewer'].strip() and v['reviewer'].strip()!=r['author'].strip() and v['reason'].strip(),'reviewer')
        require(r['model']==MODEL+'@'+REV and r['version']=='0.6' and r['rights']=='cleared' and r['source'].strip(),'provenance')
        require(all(r[k].strip() for k in ('draft','critique','revision','author','model')),'missing field')
        section=r['section']
        require(re.fullmatch(r's(0[1-9]|[12]\d|3[01])',section),'bad section')
        clause=(ROOT/'full/Constitution.zh.md').read_text(encoding='utf8').split('<a id="'+section+'"></a>')[1].split('<a id=')[0]
        require(sha(clause)==r['clause_hash'],'stale clause')
        choice=v['decision']
        require(choice in ('drop','tie','draft','revision'),'decision')
        if choice=='drop':
            continue
        a,b=r['revision'],r['draft']
        if choice=='draft':
            a,b=b,a
        if choice=='tie':
            b=None
        else:
            require(a.strip()!=b.strip(),'false preference')
        result.append(dict(id=r['id'],prompt=r['prompt'],history=r.get('history',[]),chosen=a,rejected=b,audit=sha([r,v])))
    require(result,'no accepted records')
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['generate','prepare'])
    p.add_argument('input',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--votes',type=Path)
    p.add_argument('--holdout',type=Path,required=True)
    args=p.parse_args()
    rows=read(args.input)
    hold=read(args.holdout)
    require(hold and all(q['rubric'].strip() for q in hold),'independent holdout required')
    check_split(rows,hold)
    if args.mode=='generate':
        model=MODEL+'@'+REV
        require(model in [x['id'] for x in local('models')['data']],'model unavailable')
        generated=[generate(r,model) for r in rows]
        write(args.out,generated)
        write(str(args.out)+'.review.json',[dict(key=sha(r),reviewer='',decision='',reason='') for r in generated])
    else:
        write(args.out,approved(rows,read(args.votes),hold))
