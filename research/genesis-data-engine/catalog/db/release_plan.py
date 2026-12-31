"""Offline Genesis dataset planning. All outputs are inventory reports, never training data."""
import argparse,collections,contextlib,csv,hashlib,io,json,os,sqlite3,sys,tempfile,zipfile
from pathlib import Path

INPUTS={
 'genesis19.sqlite':'f8769f9dd7660892a133f49f99359e965531631497ffa82187485c4ca96ed204',
 'review.sqlite':'29a5512b02b932b7b285878090372e1eb1456edea9ba5cd37c57ada0daa68522',
 'quality.sqlite':'5c8e2f52b9a9920ec1162f359c04556a92ee66fec921369cd05ca35ec1d3273c',
 'Genesis-Evidence-22.zip':'1669d0dae12b1ebae81e45585e416533ffcf944825ca52308bfd64590ac89ae0'}
WEIGHTS=dict(science=25,code=20,tools=15,long=10,chinese=20,constitution=10)
TAGS=dict(science='math aqua orca qasc quartz gsm',code='code in-G19-swe in-G19-mb',
          tools='apigen wcall in-G19-call glaive hermes',long='slong long',chinese='cmrc in-G19-zh in-G19-mag belle coig',
          constitution='scenarios',unassigned='chat thinking aya edit if ropes squad in-G19-help')
DOMAIN={a:name for name,aliases in TAGS.items() for a in aliases.split()}
MAG_CODE='zh_Coding & Debugging'
MAG_MATH=('zh_Math','zh_Reasoning')
def require(value,message):
    if not value:raise ValueError(message)
def filehash(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def canonical(obj):return json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)
def digest(obj):return hashlib.sha256(canonical(obj).encode()).hexdigest()
def rows(z,k):return csv.DictReader(io.TextIOWrapper(z.open(k),encoding='utf-8-sig',newline=''))
def alloc(weights,target):
    require(type(target)==int and 0<target<=10**9 and set(weights)==set(WEIGHTS),'bad categories or count')
    require(all(type(x)==int and 0<=x<=100 for x in weights.values()) and sum(weights.values())==100,'integer percentages must total 100')
    out={k:v*target//100 for k,v in weights.items()}
    for k in sorted(weights,key=lambda k:(-(weights[k]*target%100),k))[:target-sum(out.values())]:
        out[k]+=1
    return out
def ro(p):
    c=sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True)
    c.execute('pragma trusted_schema=off')
    c.execute('pragma mmap_size=268435456')
    return c

SCHEMA="""
CREATE TABLE snapshot(version TEXT PRIMARY KEY,binding TEXT NOT NULL);
CREATE TABLE source(f INTEGER PRIMARY KEY,alias TEXT UNIQUE NOT NULL,sha TEXT NOT NULL,domain TEXT NOT NULL);
CREATE TABLE grades(f INTEGER REFERENCES source,pos INTEGER NOT NULL,grade INTEGER NOT NULL CHECK(grade BETWEEN 0 AND 4),
    reason TEXT NOT NULL,domain TEXT NOT NULL,stage TEXT NOT NULL CHECK(stage IN('sft','preference','blocked')),
    PRIMARY KEY(f,pos)) WITHOUT ROWID;
CREATE TABLE audit22(pos INTEGER PRIMARY KEY,raw_line INTEGER NOT NULL UNIQUE,group_id TEXT NOT NULL,
    tag TEXT NOT NULL,continuous INTEGER NOT NULL,probe INTEGER NOT NULL,old_priority INTEGER,ordinal INTEGER);
CREATE TABLE upstream(a INTEGER PRIMARY KEY,b INTEGER UNIQUE NOT NULL,signal TEXT NOT NULL,pos_a INTEGER,pos_b INTEGER);
CREATE TABLE focus(pos INTEGER PRIMARY KEY,group_id TEXT NOT NULL,raw_line INTEGER NOT NULL,old_priority INTEGER,probe INTEGER NOT NULL);
CREATE VIEW coordinator AS SELECT f.*,a.tag,a.continuous,a.ordinal,0 AS train_allowed
    FROM focus f LEFT JOIN audit22 a USING(pos);
CREATE VIEW inventory AS SELECT s.alias,g.pos,g.domain,g.stage,g.grade,g.reason,0 AS train_allowed
    FROM grades g JOIN source s USING(f);
CREATE VIEW training AS SELECT * FROM inventory WHERE train_allowed=1;
"""
def add_evidence(c,rev,q,z):
    zh={p:(j,h.hex(),g.hex()) for p,j,h,g in q.execute('select pos,raw_line,prompt_sha,group_hint from zh')}
    origins={p:(j,h.hex()) for p,j,h in rev.execute("select pos,raw_line,h from origin where src='zh'")}
    require({p:t[:2] for p,t in zh.items()}==origins and len(zh)==4496,'R19 and R21 differ')
    old=dict(q.execute('select pos,priority from worklist'))
    probes={r[0] for r in q.execute('select pos from probe')}
    blind=dict(rev.execute("select pos,ordinal from sample where src='zh'"))
    raw={j:p for p,(j,_,_) in zh.items()}
    up={}
    for i,r in enumerate(rows(z,'upstream.csv')):
        a,b=int(r['a']),int(r['b'])
        require((i,i+3996)==(a,b) and i<3996,'upstream offset')
        require(all(r['pos_'+k]==str(raw.get(j,'')) for k,j in [('a',a),('b',b)]),'upstream locator')
        c.execute('insert into upstream values(?,?,?,?,?)',(a,b,r['signal'],raw.get(a),raw.get(b)))
        up[a]=up[b]=(a,b,r['signal'])
    require(len(up)==7992,'missing upstream')
    flagged=set()
    for fn in ('review55.csv','followup12.csv'):
        for r in rows(z,fn):
            pos=int(r['pos'])
            j,h,g=zh[pos]
            require(r['src']=='zh' and r.get('alias','in-G19-zh')=='in-G19-zh' and r['train_allowed']=='False','unauthorized evidence')
            require(j==int(r['raw_line']) and h==r['origin_h'] and r['ordinal']==str(blind.get(pos,'')),'origin mismatch')
            require(r['probe_verified']==str(pos in probes),'probe mismatch')
            if fn=='review55.csv':
                if r['peer_pos']:
                    other=int(r['peer_pos'])
                    require(other!=pos and zh[other][2]==g,'peer mismatch')
                require(r['continuous']==str(3910<=pos<=3923),'run mismatch')
                tag=r['issue']
            else:
                require(up[j]==(int(r['upstream_a']),int(r['upstream_b']),r['signal']),'unmatched upstream')
                tag='upstream_'+r['signal']
            c.execute('insert into audit22 values(?,?,?,?,?,?,?,?)',
                      (pos,j,g,tag,r.get('continuous')=='True',pos in probes,old.get(pos),blind.get(pos)))
            flagged.add(pos)
    require((len(flagged),len(flagged&set(old)),len(flagged&probes))==(67,48,6),'round coverage')
    groups={zh[p][2] for p in flagged|set(old)}
    for p,(j,_,g) in zh.items():
        if g in groups:c.execute('insert into focus values(?,?,?,?,?)',(p,g,j,old.get(p),p in probes))
    return {r[0] for r in c.execute('select pos from focus')}

def evidence_codes(reg):
    flags={}
    for p,kind,detail in reg.execute("""select pos,kind,detail from evidence19 join file19 using(f)
                      where alias='code' and kind in ('run17','pilot16','retry17','static17')"""):
        d=json.loads(detail)
        status=flags.setdefault(p,set())
        if kind=='static17':
            if d['same_ast']=='True':status.add('similar_code')
            if d['static']!='eligible':status.add('insufficient_tests')
        else:
            f=d.get('flags',d.get('single_instance_per_test',''))
            status.add('passed' if f=='P'*10 else 'incomplete')
    return flags

def grade_code(flags):
    if 'incomplete' in flags:return 1,'incomplete_tests'
    if 'similar_code' in flags:return 1,'similar_code'
    if 'passed' in flags:return 4,'ten_tests'
    if 'insufficient_tests' in flags:return 2,'no_local_verification'
    return 2,'static_only'

def populate(c,reg,rev,q,z):
    focus=add_evidence(c,rev,q,z)
    code=evidence_codes(reg)
    older={p for p, in rev.execute("select distinct old_pos from related where relation='different' and anchor='registered'")}
    extra={p:t for p,t in rev.execute("select pos,signal from origin where src='mag'")}
    require(not reg.execute('select 1 from note19 limit 1').fetchone() and not rev.execute('select 1 from opinion limit 1').fetchone(),'new reviews need a fresh snapshot')
    sources=list(reg.execute('select f,alias,sha from file19 order by f'))
    require(set(a for _,a,_ in sources)==set(DOMAIN),'unmapped source')
    for f,a,h in sources:
        domain=DOMAIN[a]
        stage='preference' if a in ('in-G19-call','in-G19-help') else 'sft'
        c.execute('insert into source values(?,?,?,?)',(f,a,h,domain))
        if a=='in-G19-zh':
            require(dict(reg.execute('select pos,h from record19 where f=?',(f,)))==dict(q.execute('select pos,prompt_sha from zh')),'wrong registry')
        def generate():
            for pos,state,signal in reg.execute('select pos,state,signal from record19 where f=? order by pos',(f,)):
                area=domain
                if state!='pending':
                    yield f,pos,0,state,area,'blocked'
                    continue
                if a=='in-G19-mag':
                    t=extra[pos]
                    if t==MAG_CODE:area='code'
                    if t in MAG_MATH:area='science'
                if a=='code':grade,why=grade_code(code[pos])
                elif a=='in-G19-zh' and pos in focus:grade,why=1,'zh_review'
                elif a=='wcall' and pos in older:grade,why=1,'different_preference'
                elif a=='in-G19-zh':grade,why=3,'entity_span_only'
                elif signal in ('exact_span','numeric_agreement','substring'):grade,why=3,signal
                else:grade,why=2,'not_independently_checked'
                yield f,pos,grade,why,area,stage
        c.executemany('insert into grades values(?,?,?,?,?,?)',generate())

def bound_files(folder):
    for k,h in INPUTS.items():
        path=folder/k
        require(path.is_file() and not path.is_symlink() and filehash(path)==h,'unrecognized input '+k)
        if k.endswith('.sqlite'):
            require(not any(Path(str(path)+x).exists() for x in ['-wal','-shm','-journal']),'requires closed snapshot')

def plan(c,weights,target):
    budget=alloc(weights,target)
    table={k:dict(target=n,sft_review=0,preference_review=0,priority=0,approved=0) for k,n in budget.items()}
    table['unassigned']=dict(target=0,sft_review=0,preference_review=0,priority=0,approved=0)
    for domain,stage,g,n in c.execute('select domain,stage,grade,count(*) from grades where grade>0 group by 1,2,3'):
        table[domain]['priority' if g==1 else stage+'_review']+=n
    for r in table.values():
        r['sft_inventory_gap']=max(0,r['target']-r['sft_review'])
        r['approval_gap']=r['target']-r['approved']
    return dict(target=target,weights=weights,allocation=table,approved=0)

def report(c):
    require(c.execute('pragma integrity_check').fetchall()==[('ok',)] and not c.execute('pragma foreign_key_check').fetchone(),'integrity')
    version,identity=c.execute('select * from snapshot').fetchone()
    identity=json.loads(identity)
    require(version==digest(identity) and identity['inputs']==INPUTS,'snapshot mismatch')
    def scalar(sql):return c.execute(sql).fetchone()[0]
    labels=['excluded','review_first','unverified','partial_check','tests_passed']
    counts={labels[k]:v for k,v in c.execute('select grade,count(*) from grades group by grade')}
    require(sum(counts.values())==1561049 and counts['excluded']==855331,'inventory drift')
    require(not scalar('select count(*) from training') and not scalar("select count(*) from grades where (grade=0)<>(stage='blocked')"),'unexpected eligibility')
    require(not scalar("select count(*) from grades g join source s using(f) join focus z using(pos) where alias='in-G19-zh' and grade<>1"),'missed priority')
    zh=dict(rows=scalar('select count(*) from focus'),groups=scalar('select count(distinct group_id) from focus'),
            r22=scalar('select count(*) from audit22'),new=scalar('select count(*) from audit22 where old_priority is null'),
            derived=scalar('select sum(probe) from focus'),consecutive=scalar('select sum(continuous) from audit22'))
    require(list(zh.values())==[109,65,67,19,10,14],'focus coverage')
    return dict(version=version,addresses=sum(counts.values()),grades=counts,zh=zh,
        by_reason=dict(c.execute('select reason,count(*) from grades group by reason')),
        restrictions=['no_released_records','no_independent_opinions_on_locked_review_snapshot',
          'rights_privacy_and_holdout_not_signed_off','no_approved_model_template_or_token_budget'],
        training_ready=False,baseline=plan(c,identity['weights'],identity['target']))

def build(folder,out,weights,target):
    require(not out.exists(),'destination exists')
    alloc(weights,target)
    bound_files(folder)
    binding=dict(inputs=INPUTS,rule_sha=filehash(Path(__file__)),weights=weights,target=target,unit='examples',schema=1)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp,contextlib.ExitStack() as stack:
        dest=Path(tmp)/'stage'
        reg,rev,q=[stack.enter_context(contextlib.closing(ro(folder/k))) for k in list(INPUTS)[:3]]
        for db in (reg,rev,q):
            require(not db.execute('select 1 from training limit 1').fetchone(),'input no longer empty; requires new approval rules')
        with contextlib.closing(sqlite3.connect(dest)) as c:
            c.executescript('PRAGMA foreign_keys=ON;PRAGMA cache_size=-128000;'+SCHEMA)
            c.execute('insert into snapshot values(?,?)',(digest(binding),canonical(binding)))
            with zipfile.ZipFile(folder/'Genesis-Evidence-22.zip') as z:populate(c,reg,rev,q,z)
            result=report(c)
            c.commit()
        dest.chmod(0o600)
        bound_files(folder)
        os.link(dest,out)
    return result

def preflight(path,manifest):
    receipt=json.loads(manifest.read_bytes())
    require(receipt['sha256']==filehash(path),'file changed')
    require(not any(Path(str(path)+s).exists() for s in ['-wal','-shm','-journal']),'close before checking')
    with contextlib.closing(ro(path)) as c:
        checked=report(c)
        require(checked==receipt['report'],'receipt mismatch')
        require(json.loads(c.execute('select binding from snapshot').fetchone()[0])['rule_sha']==filehash(Path(__file__)),'rule mismatch')
    return dict(version=checked['version'],training_ready=checked['training_ready'],approved=checked['baseline']['approved'],
                restrictions=checked['restrictions'])

def main():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument('db',type=Path)
    sub=p.add_subparsers(required=True,dest='cmd')
    for cmd in ('build','plan'):
        a=sub.add_parser(cmd)
        a.add_argument('--weights',type=Path,help='JSON object with six integer percentages')
        a.add_argument('--target',type=int,default=1000000)
        if cmd=='build':a.add_argument('inputs',type=Path)
    sub.add_parser('summary')
    sub.add_parser('preflight').add_argument('receipt',type=Path)
    a=sub.add_parser('locate')
    a.add_argument('alias');a.add_argument('pos',type=int)
    sub.add_parser('focus')
    args=p.parse_args()
    if args.cmd in ('build','plan'):
        weights=json.loads(args.weights.read_text()) if args.weights else WEIGHTS
    if args.cmd=='build':
        result=build(args.inputs,args.db,weights,args.target)
        return dict(sha256=filehash(args.db),report=result)
    if args.cmd=='preflight':return preflight(args.db,args.receipt)
    with contextlib.closing(ro(args.db)) as db:
        if args.cmd=='summary':return report(db)
        if args.cmd=='plan':return plan(db,weights,args.target)
        db.row_factory=sqlite3.Row
        if args.cmd=='focus':
            return [dict(r) for r in db.execute('select * from coordinator order by group_id,pos')]
        row=db.execute('select * from inventory where alias=? and pos=?',(args.alias,args.pos)).fetchone()
        require(row,'unknown address')
        return dict(row)
if __name__=='__main__':
    result=main()
    print(json.dumps(result,ensure_ascii=False,indent=2))
    if sys.argv[2]=='preflight' and not result['training_ready']:sys.exit(2)
