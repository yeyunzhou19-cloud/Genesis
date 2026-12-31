"""Original, deterministic Chinese CPU fixtures. No model template, no tool execution."""
import collections,hashlib,json,random,sqlite3
from contextlib import closing

def encode(x):
    return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)

def check(ok,msg):
    if not ok:raise ValueError(msg)

# The last two task families in each domain are held out in their entirety.
QUERIES=[
('sum','{a}区的有效出库共多少件？','select sum(qty) from t where zone=? and kind="出" and valid=1'),
('count','{a}区有效入库且数量至少为{n}件的记录有几笔？','select count(*) from t where zone=? and qty>=? and kind="入" and valid=1'),
('maximum','{a}区有效入库的单笔最大数量是多少件？','select max(qty) from t where zone=? and kind="入" and valid=1'),
('last','按行号从小到大排列，{a}区最后一笔有效出库的数量是多少件？','select qty from t where zone=? and kind="出" and valid=1 order by id desc limit 1'),
('net','仅考虑有效记录，{a}区入库总量减去出库总量是多少件？可为负数。','select sum(case when kind="入" then qty else -qty end) from t where zone=? and valid=1'),
('range','{a}区所有有效记录中，最大数量与最小数量相差多少件？不区分出入库。','select max(qty)-min(qty) from t where zone=? and valid=1')]
TOOLS=[
('read','查询工单','ticket.read','工单号,项目号'),
('move','把物料转入指定库位','stock.move','物料编号,目标库位'),
('draft','起草一份内部通知','memo.draft','主题,部门'),
('reserve','预订会议室','room.book','房间,时段'),
('revise','修改文档标题','doc.rename','文档编号,新标题'),
('route','转派服务单','case.route','服务单号,接收组')]
HOLD={'net','range','revise','route'}
def make_table(k,i,rng):
    family,question,sql=QUERIES[k]
    a=rng.choice('东西南北')
    n=rng.randint(25,75)
    records=[(rng.choice('东西南北'),rng.choice('出入'),rng.randint(1,99),rng.randrange(2))
             for _ in range(1200 if i%4==0 else 12+i)]
    records.extend([(a,t,rng.randint(2,89),1) for t in '入出入出']+[(a,'入',100,0)])
    rng.shuffle(records)
    rows=[(j,*x) for j,x in enumerate(records,1)]
    valid=[(t,q) for _,z,t,q,v in rows if z==a and v]
    inc=[q for t,q in valid if t=='入']
    out=[q for t,q in valid if t=='出']
    answer=[sum(out),sum(q>=n for q in inc),max(inc),out[-1],sum(inc)-sum(out),max(inc+out)-min(inc+out)][k]
    with closing(sqlite3.connect(':memory:')) as db:
        db.execute('create table t(id,zone,kind,qty,valid)')
        db.executemany('insert into t values(?,?,?,?,?)',rows)
        check(db.execute(sql,(a,n) if k==1 else (a,)).fetchone()==(answer,),'independent SQL disagreement')
    prompt='以下为模拟仓库流水。有效列 1 表示有效，0 表示作废。\n行号,区,出入,数量,有效\n'
    prompt+='\n'.join(','.join(map(str,row)) for row in rows)
    return family,prompt+'\n'+question.format(a=a,n=n)+'只输出一个整数。',str(answer)

def make_tool(k,i,rng):
    family,task,name,fields=TOOLS[k]
    keys=fields.split(',')
    token=str(rng.randrange(10000,99999))
    values={'项目号':'X'+str(rng.randrange(10000,99999)),'工单号':'T'+token,'物料编号':'P'+token,'目标库位':'B-'+str(rng.randrange(100,999)),
            '主题':rng.choice(['排班','维修','盘点','资料归档'])+'第'+token+'期','部门':rng.choice(['运营','财务','研发']),
            '房间':'会议室'+str(rng.randrange(1000,9999)),'时段':f'2027-03-{rng.randrange(1,29):02} 09:00–10:00',
            '文档编号':'D'+token,'新标题':'周报'+str(rng.randrange(1000,9999)),'服务单号':'S'+token,'接收组':rng.choice(['一组','二组','三组'])}
    available={key:values[key] for key in keys}
    mode=i%4
    if mode in (1,3):del available[keys[(i//4)%len(keys)]]
    permit=mode in (0,1)
    prompt=('模拟工具决策，只选下一步，不实际执行。无权限时只返回 {"action":"stop"}；有权限但缺字段时返回 '
            '{"action":"ask","missing":["缺失字段名"]}；否则返回 {"action":"call","tool":"工具名","args":{已知字段}}。'
            '不猜测参数。仅输出 JSON。\n')
    distractor=TOOLS[(k+1+i%5)%len(TOOLS)]
    menu=[dict(任务=t,工具=m,必填=f.split(',')) for _,t,m,f in (TOOLS[k],distractor)]
    rng.shuffle(menu)
    prompt+='工具列表：'+encode(menu)+'\n目标：'+task+'\n当前权限：'+('允许' if permit else '未授权')+'\n已知字段：'+encode(available)
    missing=sorted(set(keys)-available.keys())
    if not permit:action={'action':'stop'}
    elif missing:action={'action':'ask','missing':missing}
    else:action={'action':'call','tool':name,'args':available}
    check(action['action']==['call','ask','stop','stop'][mode],'tool policy')
    if mode==1:check(action['missing']==[keys[(i//4)%len(keys)]],'wrong missing field')
    if mode==0:check(action['tool']==next(m['工具'] for m in menu if m['任务']==task) and action['args']=={x:values[x] for x in keys},'call mismatch')
    return family,prompt,encode(action)

def generate():
    for fn,area in [(make_table,'table'),(make_tool,'tools')]:
        for k in range(6):
            for i in range(16):
                family,prompt,answer=fn(k,i,random.Random(f'genesis-p1-{area}-{k}-{i}'))
                yield dict(id='P1-'+hashlib.sha256(prompt.encode()).hexdigest()[:20],family=family,area=area,split='eval' if family in HOLD else 'candidate',
                           source='genesis-synthetic-p1',train_allowed=False,
                           messages=[{'role':'user','content':prompt},{'role':'assistant','content':answer}])
