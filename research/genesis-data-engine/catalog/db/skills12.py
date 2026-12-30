"""Original Chinese read-only tool decisions and revision-ledger tasks."""
import json,sys,random,re
from pathlib import Path
from warehouse import add,dump,digest
from audit04 import build


def tasks():
    for i in range(24):
        site=['南湖','青禾','春山','北岸','青松','星河'][i%6]+str(i//6+1)+'馆'
        day=f'2030-04-{i+1:02d}'
        line='工具仅有查余座 seats(site,date) 和查开放时间 hours(site,date)，两个参数都必填，日期格式 YYYY-MM-DD。只返回 JSON，格式为 {"tool":"工具名","args":{"site":"馆名","date":"日期"}}。缺参数时返回 {"ask":"参数名"}，不支持时返回 {"unsupported":true}。'
        args=dict(site=site,date=day)
        for j,(q,answer) in enumerate([
            (f'帮我看看{site}在{day}还有几个空位。',dict(tool='seats',args=args)),
            (f'{day}那天{site}几点关门？',dict(tool='hours',args=args)),
            (f'查一下{site}还有多少空位。',dict(ask='date')),
            (f'替我在{site}预订{day}的座位。',dict(unsupported=True))]):
            yield dict(skill='tool',group='library-tools',prompt=line+q,example=dump(answer),verification='schema_fixture')
        rng=random.Random(i)
        ledger=[]
        for n in range(96):
            key=f'{site}展架{n:02d}'
            ledger.append((key,1,rng.randrange(1,99)))
        target=ledger[(i*17)%96][0]
        ledger.extend([(target,2,rng.randrange(1,99)),(target,3,rng.randrange(1,99))])
        rng.shuffle(ledger)
        body='\n'.join(f'{k} 版本{v} 库存{a}' for k,v,a in ledger)
        value=max((v,a) for k,v,a in ledger if k==target)[1]
        yield dict(skill='ledger',group='version-ledger',prompt=f'各条记录独立标明版本。只取同一展架版本号最大的记录，忽略出现顺序。\n{body}\n{target}的最新库存是多少？只写整数。',
                   example=str(value),verification='version_lookup')


def extend(db):
    if db.execute("select count(*) from item where artifact='general07'").fetchone()[0]!=40:
        raise ValueError('round 07 required')
    data=list(tasks())
    if len({d['prompt'] for d in data})!=120: raise ValueError('coverage')
    db.execute("insert into artifact values('skills12','Genesis','12','skills12.py',?)",(digest(dump(data)),))
    for n,d in enumerate(data):
        add(db,f'skills12:{n:03}','skills12','skills12:'+d['group'],'candidate',d['prompt'],d,['unreviewed','rights_pending'])
    db.execute('drop table audit04')


if __name__=='__main__':
    print(json.dumps(build(Path(sys.argv[1]),Path(sys.argv[2]),extend),indent=2))
