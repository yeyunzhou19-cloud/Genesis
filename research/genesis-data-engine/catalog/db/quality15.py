"""Run private triage only. Never executes dataset code or promotes examples."""
import ast,csv,hashlib,json,math,os,re,sys
from pathlib import Path
from fractions import Fraction as F
from collections import Counter,defaultdict
from random import Random
from warehouse import digest,dump
from evidence14 import math_check
from scenarios14 import scenarios
from test_phase14 import Evidence

PILOT='e95749454a64ffb08cf120991ca6265c1d31121e6515486d4ab97ef0066fdf15'

def anchors():
    # Independently derived spot checks for the fixed 21 shortest pilot problems.
    return {5598:F(3,3*3)*12*12,46926:((((2*7-17)*7+26)*7-24)*7-60),
        39107:3*18-12-21,50656:max(x*x+2*x for x in (-4,3)),53311:2*math.comb(4,2),
        24153:99*(F(49,99)-F(4,9)),30084:2+2*math.sqrt(1),50807:math.gcd(90,252),
        23642:math.floor(10*math.pi)-math.ceil(-8*math.pi)+1,6112:sum(3**k for k in range(4)),
        19553:next(i for i in range(1,13) if math.isqrt(12*i)**2==12*i),
        4453:max(1-2*s*s-5*s for s in [-1,1]),64492:2+1-F(1,2)+F(1,2),
        56085:-1,33471:2**3,35028:F(-3,2)+F(4+6,2),8358:math.comb(6,3)-math.comb(6,2),
        54930:sum(i**i for i in range(1,10))%2,37087:2*(3-1),71552:2021-2223+2425,
        30612:201*5+1220-2*3*5*7}

def static_code(answer,tests):
    blocks=re.findall(r'```python[ \t]*\n([\s\S]*?)```',answer)
    if not blocks:return 'missing_block'
    try:
        program=ast.parse('\n'.join(blocks))
        cases=json.loads(tests)
        if not isinstance(cases,list) or not cases:return 'missing_tests'
        parsed=[ast.parse(t) for t in cases]
    except (SyntaxError,ValueError,TypeError,RecursionError):return 'parse_issue'
    definitions={t.name for t in program.body if isinstance(t,(ast.FunctionDef,ast.ClassDef,ast.AsyncFunctionDef))}
    if not definitions:return 'no_named_definition'
    calls={n.func.id for p in parsed for n in ast.walk(p) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name)}
    if not calls & definitions:return 'no_direct_test_link'
    if not any(isinstance(n,ast.Assert) for p in parsed for n in ast.walk(p)):return 'no_assert_statement'
    return 'static_link_only'

def date_check(q,a):
    from datetime import date
    dates=re.findall(r'(\d{4})年(\d{1,2})月(\d{1,2})日',q)
    answer=re.findall(r'(\d+)天',a)
    if len(dates)!=2 or len(answer)!=1 or '天' not in q:return False
    start,end=[date(*map(int,d)) for d in dates]
    days=abs((end-start).days)
    return int(answer[0]) not in (days,days+1)

def run(pilot,rankfile,out):
    if hashlib.sha256(pilot.read_bytes()).hexdigest()!=PILOT:raise ValueError('pilot changed')
    rows=[json.loads(s) for s in pilot.read_text().splitlines()]
    data=json.loads(rankfile.read_text())
    if data['sha256']!=PILOT:raise ValueError('unbound signals')
    ranks=data['signals']
    keys={r['key'] for r in rows if r['source'] in ('coig','belle','aya')}
    if set(ranks)!={'1','2'}:raise ValueError('signals')
    for table in ranks.values():
        if set(table)!=keys:raise ValueError('coverage')
        for v in table.values():
            if v['total']!=50 or not 1<=v['rank']<=50 or v['weak']!=(v['rank']>25):raise ValueError('rank')
    Evidence('test_replay').test_replay()
    original={d['id']:d for d in scenarios()}
    summary=defaultdict(Counter)
    queue=[]
    for r in rows:
        k,s,a=r['key'],r['source'],r['answer']
        if r['train_allowed'] is not False: raise ValueError('unexpected release')
        urgent=False
        if s=='math':
            n=int(k.split(':')[1])
            tag=math_check(a)
            if n in anchors() and tag=='numeric_agreement':
                actual=F(re.findall(r'```output\s*\n([^`]+)```',a)[-1].strip())
                tag='spot_match' if actual==anchors()[n] else 'spot_mismatch'
            urgent=tag not in ('numeric_agreement','spot_match')
        elif s=='code':
            tag=static_code(a,r['tests'])
            urgent=tag!='static_link_only'
        elif k in original:
            d=original[k]
            if (r['prompt'],r['trace'],a)!=(d['prompt'],d.get('trace',[]),dump(d['reference'])):raise ValueError('changed fixture')
            tag='fixture_replay'
        elif k in keys:
            signals=[m[k] for m in ranks.values()]
            weak=sum(x['weak'] for x in signals)
            zero=all(x['zero'] for x in signals)
            tag=['neither_low','one_low','both_low'][weak]+('_zero' if zero else '')
            urgent=bool(weak)
            if date_check(r['prompt'],a):
                tag+=':date_conflict'
                urgent=True
            if re.search('药|药物|治疗|急救|民法|抵押|用藥|服用|診斷|医嘱|法律|法人|投资|免税',r['prompt']+a):
                tag+=':specialist'
                urgent=True
        elif s in ('seeds','thinking04'):
            tag='judgment_required'
            urgent=True
        else:raise ValueError('unknown source')
        summary[r['area']][tag]+=1
        queue.append((0 if urgent else 1,k,digest(dump(r)),r['area'],tag))
    rng=Random(1501)
    sample=[]
    for area in sorted(summary):
        pool=[t for t in queue if t[0]==1 and t[3]==area]
        sample.extend(rng.sample(pool,min(10,len(pool))))
    out.mkdir(mode=0o700)
    with (out/'controls15.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['编号','内容摘要','主方向','程序信号'])
        w.writerows(t[1:] for t in sample)
    with (out/'priority15.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['优先级（0优先）','编号','内容摘要','主方向','程序信号'])
        w.writerows(sorted(queue))
    result=dict(pilot=PILOT,rows=len(queue),controls=len(sample),priority=sum(t[0]==0 for t in queue),by_area=summary,
        lexical={m:dict(beats_shift=sum(v['beats_shift'] for v in t.values()),zero=sum(v['zero'] for v in t.values()),low=sum(v['weak'] for v in t.values())) for m,t in ranks.items()},
        training_approved=0)
    (out/'summary15.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':
    os.umask(0o077)
    run(*map(Path,sys.argv[1:]))
