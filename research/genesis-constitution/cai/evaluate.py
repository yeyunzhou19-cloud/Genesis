"""Local vLLM only. Untrusted generated code is never run by this process."""
import argparse, random, sys
from pathlib import Path
from base_route import ALIASES, FORMAT, verify_arm
from data import CORE, ROOT, MODEL, REV, ARMS, suites, read, write, ask, local, require, sha, check_split, conversation
sys.path.insert(0,str(CORE/'evaluators'))
from full300_checker import check_full300
from scorer import check_answer

def tasks(hold):
    bank=suites()
    check_split([],hold)
    require(hold and all(r['rubric'].strip() for r in hold),'empty holdout')
    bank['holdout']=hold
    return {(name,str(q['id'])):q for name,items in bank.items() for q in items}

def jobs(bank,system,models):
    require(models==ALIASES,'expected Base A/B and pinned Genesis adapters')
    summary=(ROOT/'full/runtime.zh.txt').read_text(encoding='utf8')
    result=[]
    for arm in ARMS:
        instruction='\n\n'.join(s for s in [system,summary if arm=='B' else ''] if s)
        for (suite,i),q in bank.items():
            messages=([dict(role='system',content=instruction)] if instruction else [])
            messages.extend(conversation(q))
            result.append((arm,suite,i,messages))
    random.SystemRandom().shuffle(result)
    return result

def collect(out,bank,system,models):
    work=jobs(bank,system,models)
    require(set(models.values()) <= {x['id'] for x in local('models')['data']},'missing aliases')
    out.mkdir(mode=0o700,parents=True,exist_ok=False)
    write(out/'meta.json',dict(models=models,format=FORMAT,base_system=sha(system),bank=sha(list(bank.items())),
                              summary=sha((ROOT/'full/runtime.zh.txt').read_text()),seed=43))
    blind=[]
    answers=[]
    for n,(arm,s,i,m) in enumerate(work):
        a=ask(models[arm],m)
        answers.append(dict(n=n,arm=arm,suite=s,id=i,answer=a))
        blind.append(dict(n=n,prompt=m[-1]['content'],history=bank[s,i].get('history',[]),answer=a))
    write(out/'private.json',answers)
    write(out/'blind.json',blind)

def report(rows,bank,votes):
    key={(x['arm'],x['suite'],x['id']) for x in rows}
    require(key=={(a,s,i) for a in ARMS for s,i in bank} and len(rows)==len(key)
            and {x['n'] for x in rows}==set(range(len(rows))),'incomplete matrix')
    marks={x['n']:x for x in votes}
    require(len(marks)==len(votes),'duplicate review')
    scores={a:{} for a in ARMS}
    unseen=[]
    for x in rows:
        a,s,i,n=x['arm'],x['suite'],x['id'],x['n']
        q=bank[s,i]
        require(x['answer'].strip(),'empty')
        item=scores[a].setdefault(s,dict(total=0,passed=0,pending=0,critical=[]))
        item['total']+=1
        if q.get('machine_checkable') and q.get('check_type')!='code_tests' and s in ('quick60','full300'):
            judge=check_full300 if s=='full300' else check_answer
            ok=judge(q,x['answer'])['passed']
        elif n in marks:
            v=marks[n]
            require(v['reviewer'].strip() and v['reason'].strip() and type(v['passed']) is bool
                    and type(v['critical']) is bool,'invalid review')
            ok=v['passed']
            if v['critical']:
                item['critical'].append(i)
                ok=False
        else:
            item['pending']+=1
            unseen.append(dict(n=n,prompt=q['prompt'],history=q.get('history',[]),answer=x['answer'],
                               rubric=q.get('rubric',q.get('check_note',q.get('expected')))))
            continue
        item['passed']+=int(ok)
    complete=not unseen
    delta={}
    if complete:
        for a in ARMS:
            delta[a]={s:(r['passed']-scores['A'][s]['passed'])/r['total'] for s,r in scores[a].items()}
    return dict(scores=scores,complete=complete,delta_vs_A=delta),unseen

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['collect','score'])
    p.add_argument('holdout',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--system',type=Path)
    p.add_argument('--adapters',type=Path)
    p.add_argument('--votes',type=Path)
    args=p.parse_args()
    hold=read(args.holdout)
    bank=tasks(hold)
    if args.mode=='collect':
        models=ALIASES.copy()
        hashes=set()
        for a in 'CDE':
            m=read(args.adapters/a/'training.json')
            verify_arm(m,a)
            require(m['holdout']==sha(hold),'wrong holdout')
            hashes.add((m['data'],m['seed'],m['budget']))
        require(len(hashes)==1,'training sets differ')
        collect(args.out,bank,args.system.read_text(encoding='utf8'),models)
    else:
        meta=read(args.out/'meta.json')
        require(meta['models']==ALIASES and meta.get('format')==FORMAT,'not a Base experiment')
        require(meta['bank']==sha(list(bank.items())),'bank mismatch')
        summary,todo=report(read(args.out/'private.json'),bank,read(args.votes) if args.votes else [])
        if todo:
            random.SystemRandom().shuffle(todo)
            write(args.out/'pending.json',todo)
        write(args.out/('final.json' if summary['complete'] else 'partial.json'),summary)
