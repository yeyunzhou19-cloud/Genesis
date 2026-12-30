"""04 -> 05, retain the old snapshot and regenerate its review index."""
import json,sys
from pathlib import Path
from warehouse import add,digest,dump,norm
from audit04 import build,ROOT


def tasks():
    for i in range(8):
        a,b=13+3*i,8+i
        n=a*b+i
        stock=2*b+(-2 if i%2 else 2)
        cases=[
            ('ceiling',f'{n}本书，每箱最多装{a}本，全部运走至少需要几个箱子？',
             (n+a-1)//a,next(k for k in range(n+1) if k*a>=n)),
            ('interval',f'从第{a}页到第{n}页，含首尾，每页只校对一次，共几页？',
             n-a+1,len(list(range(a,n+1)))),
            ('schedule',f'两人同时开始各自的任务，分别耗时{a}和{b}分钟。两人完成后共同验收{i+1}分钟。最早几分钟后结束？',
             max(a,b)+i+1,next(t for t in range(n) if t>=a and t>=b)+i+1),
            ('overlap',f'甲组有{a}人，乙组有{b}人，恰有{i}人同时参加两组。两组合计有多少名不同的人？',
             a+b-i,len(set(range(a))|set(range(a-i,a-i+b)))),
            ('batch',f'两种零件库存分别是{n}件和{stock}件，每套需前者{a}件、后者2件。最多能配多少套？',
             min(n//a,stock//2),max(k for k in range(n+1) if a*k<=n and 2*k<=stock)),
            ('clock',f'图书馆从早上8点整起每隔{a}分钟广播一次，首次也算。第{b}次广播距早上8点几分钟？',
             (b-1)*a,sum(a for _ in range(1,b)))]
        for skill,q,v,check in cases:
            if v!=check: raise ValueError(skill)
            yield dict(skill=skill,prompt=q+'只输出整数。',example=str(v),verification='dual_calculation')


def extend(db):
    if db.execute("select count(*) from item where artifact='thinking04'").fetchone()[0]!=24:
        raise ValueError('requires round 04')
    db.execute('DROP TABLE audit04')
    raw=(ROOT/'dilemmas.txt').read_text()
    if db.execute("select sha256 from artifact where id='thinking04'").fetchone()!=(digest(raw),): raise ValueError('04 source mismatch')
    edits=[
        ('监控统计显示','书店午间客流上升但销量持平。监控统计显示'),
        ('现在发现定稿要等明天重新导出','现在发现正文今天仍在改，唯一可供校对的稿件明天才能导出'),
        ('这周禁止带电子设备','例会材料尚未印刷，也没有存货。这周禁止带电子设备'),
        ('我之前把公众开放日当成了开幕日。','我之前说周五开幕有误。')]
    for before,after in edits:
        if raw.count(before)!=1: raise ValueError(before)
        raw=raw.replace(before,after)
    # Preserve prior versions in the input snapshot. No silent changes to reviewed items.
    if db.execute("select count(*) from review join item on item_id=item.id where artifact='thinking04'").fetchone()[0]:
        raise ValueError('reviewed items require explicit migration')
    db.execute("update artifact set revision='05',path='round05.py+dilemmas.txt',sha256=? where id='thinking04'",(digest(raw),))
    for i,line in enumerate(raw.splitlines(),1):
        focus,*fields=line.split('|')
        for j in range(2):
            k=f'thinking04:{i:02}{j}'
            q,a,c=fields[3*j:3*j+3]
            d=json.loads(db.execute('select payload from item where id=?',(k,)).fetchone()[0])
            if d['focus']!=focus or d['criterion']!=c: raise ValueError(k)
            d.update(prompt=q,example=a)
            db.execute('update item set payload=?,prompt_hash=? where id=?',(dump(d),digest(norm(q)),k))
    rows=list(tasks())
    db.execute("insert into artifact values('math05','Genesis','05','round05.py',?)",(digest(dump(rows)),))
    for i,d in enumerate(rows):
        add(db,f'math05:{i}', 'math05','math05:'+d['skill'],'candidate',d['prompt'],d,['unreviewed','rights_pending'])


if __name__=='__main__':
    print(json.dumps(build(Path(sys.argv[1]),Path(sys.argv[2]),extend),indent=2,sort_keys=True))
