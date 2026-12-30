"""Immutable Genesis registry. Raw artifacts stay in private, unmodified ZIPs."""
import argparse,csv,hashlib,io,json,os,re,shutil,sqlite3,sys,tempfile,zipfile
from pathlib import Path
from warehouse import norm,dump,digest

DDL="""
CREATE TABLE batch19(id TEXT PRIMARY KEY, payload_sha TEXT UNIQUE NOT NULL, provenance TEXT NOT NULL);
CREATE TABLE file19(
 f INTEGER PRIMARY KEY, batch TEXT NOT NULL REFERENCES batch19, alias TEXT NOT NULL UNIQUE,
 archive TEXT NOT NULL, member TEXT NOT NULL, sha TEXT NOT NULL UNIQUE CHECK(length(sha)=64),
 upstream TEXT NOT NULL, partition_name TEXT NOT NULL, raw_count INTEGER NOT NULL CHECK(raw_count>=0),
 UNIQUE(archive,member));
CREATE TABLE record19(
 f INTEGER NOT NULL REFERENCES file19, pos INTEGER NOT NULL CHECK(pos>=0), h BLOB NOT NULL CHECK(length(h)=32),
 cluster BLOB, signal TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN('pending','hold','open','conflict')),
 PRIMARY KEY(f,pos)) WITHOUT ROWID;
CREATE TABLE evidence19(
 f INTEGER NOT NULL, pos INTEGER NOT NULL, kind TEXT NOT NULL, detail TEXT NOT NULL,
 PRIMARY KEY(f,pos,kind), FOREIGN KEY(f,pos) REFERENCES record19) WITHOUT ROWID;
CREATE TABLE existing19(item_id TEXT PRIMARY KEY REFERENCES item,priority INTEGER NOT NULL,detail TEXT NOT NULL);
CREATE TABLE note19(
 f INTEGER NOT NULL,pos INTEGER NOT NULL,who TEXT NOT NULL,verdict TEXT NOT NULL
 CHECK(verdict IN ('recommend','revise','reject')),reason TEXT NOT NULL CHECK(length(trim(reason))>0),
 recorded TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(f,pos,who),
 FOREIGN KEY(f,pos) REFERENCES record19) WITHOUT ROWID;
CREATE VIEW inventory19 AS SELECT a.batch,a.alias,r.pos,r.signal,r.state,
 lower(hex(r.h)) AS prompt_sha,lower(hex(r.cluster)) AS family,a.archive,a.member,a.sha,
 a.upstream,a.partition_name,0 AS train_allowed FROM record19 r JOIN file19 a ON a.f=r.f;
CREATE VIEW overview19 AS SELECT a.batch,a.alias,r.state,r.signal,count(*) AS n
 FROM record19 r JOIN file19 a ON a.f=r.f GROUP BY r.f,r.state,r.signal;
"""
INDEXES="""
CREATE INDEX hash19 ON record19(substr(h,1,8));
CREATE INDEX family19 ON record19(cluster) WHERE cluster IS NOT NULL;
CREATE INDEX work19 ON record19(f,state,signal);
"""
def require(condition,msg):
    if not condition:raise ValueError(msg)

def checksum(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def connect(path,ro=True):
    db=sqlite3.connect(path.resolve().as_uri()+('?mode=ro' if ro else '?mode=rw'),uri=True)
    db.execute('PRAGMA trusted_schema=OFF')
    db.execute('PRAGMA foreign_keys=ON')
    db.execute('PRAGMA cache_size=-150000')
    db.execute('PRAGMA mmap_size=536870912')
    return db

def restricted(db,upstream):
    key=upstream.strip().removeprefix('https://huggingface.co/datasets/')
    key=key.split('/resolve/',1)[0].split('@',1)[0].rstrip('/')
    return bool(db.execute("""select 1 from source where id=? collate nocase
              and status in ('hold','eval','exclude','evaluation_only')""",(key,)).fetchone())

def enforce_policy(db,check=False):
    for f,url in db.execute("select f,upstream from file19").fetchall():
        if restricted(db,url):
            if check:
                require(not db.execute("select 1 from record19 where f=? and state='pending' limit 1",(f,)).fetchone(),'restricted source')
            else:
                db.execute("update record19 set state='hold' where f=? and state='pending'",(f,))

def audit(db):
    enforce_policy(db,check=True)
    require(db.execute('pragma integrity_check').fetchall()==[('ok',)],'integrity')
    require(not db.execute('pragma foreign_key_check').fetchone(),'foreign keys')
    require(db.execute("select count(*) from item where purpose='protected'").fetchone()==(456,),'protected')
    require(not db.execute('select 1 from training limit 1').fetchone(),'training not empty')
    require(not db.execute('select 1 from record19 r join file19 a using(f) where pos>=raw_count limit 1').fetchone(),'row bounds')
    require(not db.execute("select 1 from record19 r join file19 a using(f) where a.partition_name!='train' and state!='hold' limit 1").fetchone(),'split')

def stats(db):
    def counts(sql):return dict(db.execute(sql))
    return dict(legacy=counts('select purpose,count(*) from item group by purpose'),
      addresses=counts('select batch,count(*) from record19 join file19 using(f) group by batch'),
      states=counts('select state,count(*) from record19 group by state'),
      evidence=counts('select kind,count(*) from evidence19 group by kind'),
      existing_evidence=db.execute('select count(*) from existing19').fetchone()[0],
      files=db.execute('select count(*) from file19').fetchone()[0],
      training=db.execute('select count(*) from training').fetchone()[0])

def snapshot(old,new,change):
    if new.exists():raise FileExistsError(new)
    with tempfile.TemporaryDirectory(dir=new.parent) as folder:
        tmp=Path(folder)/'db'
        with old.open('rb') as f:
            require(f.read(16)==b'SQLite format 3\0','not sqlite')
        require(not any(Path(str(old)+s).exists() for s in ['-wal','-journal','-shm']),'close input first')
        shutil.copyfile(old,tmp)
        tmp.chmod(0o600)
        db=connect(tmp,False)
        try:
            db.execute('PRAGMA journal_mode=DELETE')
            change(db)
            audit(db)
            db.commit()
            info=stats(db)
        finally:db.close()
        with tmp.open('rb') as f:os.fsync(f.fileno())
        os.link(tmp,new)
        return info

def safe_path(folder,name):
    require(name not in ('','.','..') and Path(name).name==name and '/' not in name and '\\' not in name,'bad archive')
    p=folder/name
    require(not p.is_symlink(),'symlink')
    return p

def materialize(folder,name,member,tmp,sha):
    path=safe_path(folder,name)
    with zipfile.ZipFile(path) as z:
        require(z.namelist().count(member)==1,'nonunique member')
        require(z.getinfo(member).file_size<2**31,'member too large')
        with z.open(member) as src,tmp.open('xb') as f:shutil.copyfileobj(src,f)
    require(checksum(tmp)==sha,'shard checksum failed')

def address(db,alias,pos):
    row=db.execute('select f,archive,member,sha from file19 where alias=?',(alias,)).fetchone()
    require(row and db.execute('select 1 from record19 where f=? and pos=?',(row[0],pos)).fetchone(),'not registered')
    return row

def raw_row(db,folder,alias,pos):
    _,name,member,h=address(db,alias,pos)
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'shard'
        materialize(folder,name,member,p,h)
        if member.endswith('.parquet'):
            import pyarrow.parquet as pq
            for b in pq.ParquetFile(p).iter_batches(batch_size=256):
                if pos<b.num_rows:return b.slice(pos,1).to_pylist()[0]
                pos-=b.num_rows
        elif member.endswith('.json'):return json.loads(p.read_bytes())[pos]
        else:
            with p.open(encoding='utf-8-sig') as f:
                for i,line in enumerate(f):
                    if i==pos:return json.loads(line)
    raise ValueError('missing row')

def handoff(db,path):
    with zipfile.ZipFile(path) as z:
        require(sorted(z.namelist())==['manifest.json','rows.jsonl'],'need manifest and rows')
        require(z.getinfo('manifest.json').file_size<=65536 and z.getinfo('rows.jsonl').file_size<=512*1024**2,'oversize')
        m=json.loads(z.read('manifest.json'))
        require(m['format']=='genesis-handoff-1' and m['train_allowed'] is False,'invalid handoff')
        require(all(isinstance(m[k],str) and m[k].strip() for k in ['batch','source','revision','sha256']),'metadata')
        require(re.fullmatch('[A-Za-z0-9_-]{1,60}',m['batch']) and m['split'] in ('train','unknown','test','validation'),'bad metadata')
        require('@' not in m['source'] and m['source']==m['source'].strip(),'use canonical source ID')
        require(type(m['rows']) is int and m['rows']>0,'count')
        with z.open('rows.jsonl') as f:require(hashlib.file_digest(f,'sha256').hexdigest()==m['sha256'],'data hash')
        key='in-'+m['batch']
        old=db.execute('select provenance from batch19 where id=?',(key,)).fetchone()
        if old:
            require(old==(dump(m),),'batch name conflict')
            return False
        db.execute('insert into batch19 values(?,?,?)',(key,m['sha256'],dump(m)))
        f=db.execute('insert into file19 values(null,?,?,?,?,?,?,?,?)',
            (key,key,path.name,'rows.jsonl',m['sha256'],m['source']+'@'+m['revision'],m['split'],m['rows'])).lastrowid
        blocked=restricted(db,m["source"]) or m["split"]!="train"
        n=0
        with z.open('rows.jsonl') as src:
            for n,line in enumerate(src,1):
                require(len(line)<=4_000_000,'line too large')
                r=json.loads(line)
                require(isinstance(r.get('prompt'),str) and norm(r['prompt']),'missing prompt')
                require(isinstance(r.get('answer'),str) and r['answer'].strip(),'missing answer')
                require(r.get('train_allowed',False) is False,'row approval not accepted')
                h=hashlib.sha256(norm(r['prompt']).encode()).digest()
                duplicate=db.execute('select 1 from item where prompt_hash=? limit 1',(h.hex(),)).fetchone() or db.execute(
                    'select 1 from record19 where substr(h,1,8)=? and h=? limit 1',(h[:8],h)).fetchone()
                if duplicate and m['split'] in ('validation','test'):
                    db.execute("UPDATE record19 SET state='conflict' WHERE substr(h,1,8)=? AND h=? AND state='pending'",(h[:8],h))
                state='hold' if blocked else ('conflict' if duplicate else 'pending')
                group=r.get('group')
                require(group is None or (isinstance(group,str) and group.strip()),'invalid group')
                db.execute('insert into record19 values(?,?,?,?,?,?)',(f,n-1,h,hashlib.sha256(group.encode()).digest()[:16] if group else None,'handoff',state))
        require(n==m['rows'],'row count mismatch')
        return True

def main():
    p=argparse.ArgumentParser()
    p.add_argument('db',type=Path)
    sub=p.add_subparsers(required=True,dest='cmd')
    for cmd in ['status','verify']:sub.add_parser(cmd)
    a=sub.add_parser('list')
    a.add_argument('--alias')
    a.add_argument('--state',choices=['pending','open','hold','conflict'],default='pending')
    a.add_argument('--after',type=int,default=-1,help='exclusive row cursor for a single alias')
    a.add_argument('--limit',type=int,default=20)
    a=sub.add_parser('import-batch');a.add_argument('zip',type=Path);a.add_argument('out',type=Path)
    for cmd in ['locate','read','review']:
        a=sub.add_parser(cmd);a.add_argument('alias');a.add_argument('row',type=int)
        if cmd=='read':a.add_argument('archives',type=Path)
        if cmd=='review':
            a.add_argument('who');a.add_argument('decision');a.add_argument('reason');a.add_argument('out',type=Path)
    args=p.parse_args()
    if args.cmd in ('import-batch','review'):
        def edit(db):
            if args.cmd=='import-batch':
                require(handoff(db,args.zip),'batch already present; no change')
            else:
                f=address(db,args.alias,args.row)[0]
                who=args.who.strip().casefold()
                require(who and db.execute('select state from record19 where f=? and pos=?',(f,args.row)).fetchone()==('pending',),'not reviewable')
                db.execute('insert into note19(f,pos,who,verdict,reason) values(?,?,?,?,?)',(f,args.row,who,args.decision,args.reason))
        return snapshot(args.db,args.out,edit)
    db=connect(args.db)
    try:
        if args.cmd=='verify':audit(db)
        if args.cmd in ('status','verify'):return stats(db)
        if args.cmd=='read':return raw_row(db,args.archives,args.alias,args.row)
        db.row_factory=sqlite3.Row
        if args.cmd=='list':
            require(0<args.limit<=500 and (args.alias or args.after==-1),'use --alias for paging and limit to 500')
            sql="""SELECT a.batch,a.alias,r.pos,r.state,r.signal FROM file19 a
                JOIN record19 r ON a.f=r.f WHERE r.state=? AND r.pos>?
                AND NOT EXISTS (SELECT 1 FROM note19 n WHERE n.f=r.f AND n.pos=r.pos)"""
            values=[args.state,args.after]
            if args.alias:
                sql+=' AND a.alias=?'
                values.append(args.alias)
            return [dict(x) for x in db.execute(sql+' ORDER BY a.f,r.pos LIMIT ?',values+[args.limit])]
        f=address(db,args.alias,args.row)[0]
        return dict(location=dict(db.execute('select * from inventory19 where alias=? and pos=?',(args.alias,args.row)).fetchone()),
                    evidence=[dict(x) for x in db.execute('select kind,detail from evidence19 where f=? and pos=?',(f,args.row))],
                    review=[dict(x) for x in db.execute('select who,verdict,reason from note19 where f=? and pos=?',(f,args.row))])
    finally:db.close()
if __name__=='__main__':
    os.umask(0o077)
    print(json.dumps(main(),ensure_ascii=False,default=str,indent=2))
