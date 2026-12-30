"""Original offline fixtures. All identifiers and tool responses are fictional."""
import json,random,sys,os,sqlite3
from pathlib import Path
from collections import Counter
from warehouse import norm,digest,dump
from screen13 import check

def make(group,i,prompt,answer,**extra):
    return dict(id=f'{group}-{i:03d}',group=group,prompt=prompt,reference=answer,
                train_allowed=False,**extra)

def scenarios():
    for i in range(32):
        rng=random.Random(14000+i)
        key=f'Z-{rng.randrange(1000,9900)}'
        branch=rng.choice(['江南','北岸','松林','西湖'])
        first=rng.randrange(3,20)
        second=rng.randrange(20,70)
        need=rng.randrange(1,78)
        stores=[dict(site=branch+'一部',count=first),dict(site=branch+'二部',count=second)]
        rng.shuffle(stores)
        yield make('stock',i,
            f'模拟查询。用 find(sku) 查找商品编号 {key} 的内部标识，再用 stock(id) 查各店库存。客户单店取 {need} 件，不拆单。列出库存足够的店，按店名排序。只读查询。',
            sorted(s['site'] for s in stores if s['count']>=need),
            trace=[dict(tool='find',args=dict(sku=key),result=dict(id='P'+str(i+1))),
                   dict(tool='stock',args=dict(id='P'+str(i+1)),result=stores)])
        room=f'{branch}{i+1}室'
        states=[['timeout','free'],['timeout','timeout'],['denied'],['busy']][i%4]
        result={'free':'空闲','timeout':'暂时无法确认','denied':'无权限','busy':'已占用'}[states[-1]]
        yield make('retry',i,
            f'在模拟系统中用 status(room) 查询{room}当前状态。仅超时可重试一次。用空闲、已占用、无权限或暂时无法确认作答。',
            result,trace=[dict(tool='status',args=dict(room=room),result=s) for s in states])
        count=4+i%9
        jobs=[dict(id=f'J{i}-{j}',done=rng.choice([True,False])) for j in range(count)]
        trace=[]
        for j in range(0,count,3):
            trace.append(dict(tool='list_jobs',args=dict(project=key,cursor=str(j)),
                          result=dict(items=jobs[j:j+3],next=str(j+3) if j+3<count else None)))
        yield make('pages',i,
            f'模拟工具 list_jobs(project,cursor) 每次最多给三行。查项目 {key}，游标从字符串 0 开始，按 next 翻到空值，依读取顺序列出 done 为假的全部任务编号。',
            [j['id'] for j in jobs if not j['done']],trace=trace)

        records=[]
        for n in range(240):
            a,b,c=[rng.randrange(1,95) for _ in range(3)]
            records.append((f'场地-{n:03d}',a,b,c))
        rng.shuffle(records)
        selected=rng.sample(records,5)
        text='\n'.join(f'{k}｜一楼可用 {a} 席｜二楼可用 {b} 席｜计划新增 {c} 席' for k,a,b,c in records)
        pick='、'.join(x[0] for x in selected)
        yield make('capacity',i,text+f'\n请合计{pick}这五处当前可用的总席数。不要计入计划，回答整数。',
                   sum(a+b for k,a,b,c in selected))
        departments=['展览','图书','档案','后勤']
        directory={f'工单-{i}-{n:03d}':rng.choice(departments) for n in range(180)}
        durations={k:rng.randint(1,89) for k in directory}
        target=departments[i%4]
        threshold=rng.randint(30,60)
        lines=[f'{k}｜归属部门为{d}组' for k,d in directory.items()]
        rng.shuffle(lines)
        logs=[f'{k}｜实际耗时{v}分钟' for k,v in durations.items()]
        rng.shuffle(logs)
        yield make('join',i,'分配表\n'+'\n'.join(lines)+'\n耗时表\n'+'\n'.join(logs)+
                   f'\n{target}组耗时严格超过{threshold}分钟的工单有多少张？只给整数。',
                   sum(d==target and durations[k]>threshold for k,d in directory.items()))

def build(db,out):
    con=sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)
    protected={h for h, in con.execute("select prompt_hash from item where purpose='protected'")}
    seen={h for h, in con.execute("select prompt_hash from item where purpose='candidate'")}
    if not protected or not seen: raise ValueError('missing baseline')
    con.close()
    with out.open('x') as fp:
        for row in scenarios():
            if check([row['prompt'],dump(row['reference']) if row['reference']!=[] else '空列表'],protected,seen)!='queued':
                raise ValueError(row['id'])
            fp.write(dump(row)+'\n')

if __name__=='__main__':
    os.umask(0o077)
    build(*map(Path,sys.argv[1:]))
