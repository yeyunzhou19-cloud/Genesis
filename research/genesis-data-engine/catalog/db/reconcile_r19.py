"""Read only private source ZIPs and produce a review database, never a training export."""
import gzip, hashlib, io, itertools, json, os, sqlite3, sys, tempfile, zipfile
from pathlib import Path
from registry19 import checksum, connect, norm, require, materialize, stats, dump

BASE='4d5065f59f9e51052733971e0ff032ba46b48ea789d1614817d71ec88e66d47e'
HEAD='f8769f9dd7660892a133f49f99359e965531631497ffa82187485c4ca96ed204'
SCHEMA="""
CREATE TABLE provenance(name TEXT PRIMARY KEY,sha TEXT NOT NULL);
CREATE TABLE shard(src TEXT PRIMARY KEY,alias TEXT UNIQUE,version TEXT,member TEXT,sha TEXT,license_label TEXT,rows INTEGER);
CREATE TABLE origin(src TEXT REFERENCES shard, pos INTEGER, raw_line INTEGER, other INTEGER,
 h BLOB UNIQUE NOT NULL, family BLOB NOT NULL, signal TEXT, state TEXT, answers INTEGER,
 PRIMARY KEY(src,pos), UNIQUE(src,raw_line)) WITHOUT ROWID;
CREATE INDEX families ON origin(family);
CREATE TABLE related(raw_line INTEGER PRIMARY KEY,old_pos INTEGER,h BLOB,relation TEXT CHECK(relation IN('same','different')),signal TEXT,anchor TEXT NOT NULL CHECK(anchor IN('registered','raw_only')));
CREATE INDEX previous ON related(old_pos);
CREATE TABLE scenario(id TEXT PRIMARY KEY,line INTEGER UNIQUE,family TEXT,section TEXT,sha TEXT);
CREATE TABLE sample(id TEXT PRIMARY KEY,src TEXT,pos INTEGER,answers INTEGER,ordinal INTEGER UNIQUE,sha TEXT,
 FOREIGN KEY(src,pos) REFERENCES origin);
CREATE TABLE opinion(id TEXT REFERENCES sample,slot TEXT CHECK(slot IN('A','B')),reviewer TEXT NOT NULL,
 decision TEXT NOT NULL,reason TEXT NOT NULL,checks TEXT NOT NULL,receipt TEXT NOT NULL,created TEXT DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(id,slot),UNIQUE(id,reviewer));
CREATE TABLE assignment(slot TEXT PRIMARY KEY,reviewer TEXT NOT NULL UNIQUE);
CREATE VIEW summary AS SELECT s.id,s.src,s.pos,o.state,s.answers,
 CASE WHEN a.id IS NULL AND b.id IS NULL THEN 'unseen'
 WHEN a.id IS NULL OR b.id IS NULL THEN 'single'
 WHEN a.decision<>b.decision THEN 'disagree'
 ELSE 'agree' END AS progress,0 AS train_allowed FROM sample s JOIN origin o USING(src,pos)
 LEFT JOIN opinion a ON a.id=s.id AND a.slot='A' LEFT JOIN opinion b ON b.id=s.id AND b.slot='B';
CREATE VIEW needs_comparison AS SELECT raw_line,old_pos,signal,anchor FROM related WHERE relation='different';
CREATE VIEW training AS SELECT * FROM origin WHERE 0;
"""
def H(data):
    return hashlib.sha256(data).digest()
def fp(q):
    return H(norm(q).encode())
def same_rows(old,new):
    for name, in old.execute("select name from sqlite_master where type='table'"):
        require(name.replace('_','').isalnum(),'table name')
        where={'record19':'where f<=24','file19':'where f<=24','batch19':"where id not like 'in-G19-%'"}.get(name,'')
        query=f'SELECT * FROM "{name}" {where} ORDER BY 1,2'
        for x,y in itertools.zip_longest(old.execute(query),new.execute(query)):
            require(x==y,'legacy drift '+name)
def records(path):
    if path.suffix=='.parquet':
        import pyarrow.parquet as pq
        for batch in pq.ParquetFile(path).iter_batches(batch_size=256):
            yield from batch.to_pylist()
    else:
        with (gzip.open if path.suffix=='.gz' else open)(path,'rb') as src:
            yield from map(json.loads,src)

def fields(k,r,other):
    if k=='mb':return r['text'],[r['code']]
    if k=='swe':return r['problem_statement'],[r['patch']]
    if k=='zh':return r['inputs'],[json.loads('{'+r['targets']+'}')]
    if k=='mag':return r['instruction'],[r['response']]
    if k=='help':
        require(r['prompt']==other['prompt'],'pair mismatch')
        return r['prompt'],[r['response'],other['response']]
    if k=='call':return r['messages'][0]['content'],[r['chosen_response']['content'],r['rejected_response']['content']]
    raise ValueError('source')

def add_source(c,live,queue,pack,review,root,tmp,lock,cases):
    m=lock['meta']
    k=m['batch'].removeprefix('G19-')
    alias='in-'+m['batch']
    info=json.loads(review.read('meta/'+k+'.json'))
    require(info['role']=='candidate' and info['train_allowed'] is False and m['train_allowed'] is False,'approval')
    require((info['dataset'],info['revision'])==(m['source'],m['revision']),'source revision')
    member='raw/'+info['file']
    raw=tmp/('input'+Path(member).suffix)
    materialize(root,'Genesis-Raw-19.zip',member,raw,info['sha256'])
    zbytes=pack.read(lock['filename'])
    require(H(zbytes).hex()==lock['archive_sha256'],'batch zip')
    with zipfile.ZipFile(io.BytesIO(zbytes)) as z:
        require(json.loads(z.read('manifest.json'))==m,'manifest')
        data=z.read('rows.jsonl')
    require(H(data).hex()==m['sha256'],'payload')
    f,archive,sha,count=live.execute('select f,archive,sha,raw_count from file19 where alias=?',(alias,)).fetchone()
    require((archive,sha,count)==(lock['filename'],m['sha256'],m['rows']),'file registration')
    todo={i:(j,h,g,tag) for i,j,h,g,tag in queue.execute('select line,other,h,family,signal from candidate where source=?',(k,))}
    reg=iter(live.execute('select pos,h,cluster,state from record19 where f=? order by pos',(f,)))
    c.execute('insert into shard values(?,?,?,?,?,?,?)',(k,alias,m['revision'],member,info['sha256'],dump(info['license']),count))
    others={v[0] for v in todo.values() if v[0] is not None}
    pairs={i:r for i,r in enumerate(records(raw)) if i in others} if others else {}
    rows=iter(map(json.loads,io.BytesIO(data)))
    n=0
    for i,r in enumerate(records(raw)):
        if i not in todo:continue
        j,h,g,tag=todo.pop(i)
        pos,key,cluster,state=next(reg)
        d=next(rows)
        require((n,h,H(g.hex().encode())[:16])==(pos,key,cluster),'registration')
        require((i,j,g.hex(),tag,False)==(d['source_line'],d.get('alternative_line'),d['group'],d['signal'],d['train_allowed']),'source row')
        q,a=fields(k,r,pairs.get(j))
        actual=[d['answer']]+([d['alternative']] if 'alternative' in d else [])
        if k=='zh':actual=list(map(json.loads,actual))
        require(q==d['prompt'] and fp(q)==h and a==actual,'text or answer')
        require(state==('hold' if k=='mb' else 'pending'),'source restriction')
        if k=='call':require(r['tools']==d['tools'],'tool context')
        c.execute('insert into origin values(?,?,?,?,?,?,?,?,?)',(k,pos,i,j,h,g,tag,state,len(a)))
        if h.hex() in cases:
            line,s=cases.pop(h.hex())
            require((k,i,j,q,False)==(s['source'],s['line'],s['second'],s['question'],s['train_allowed']),'case')
            shown=s['answers']
            if k=='zh':shown=list(map(json.loads,shown))
            require(sorted(map(dump,a))==sorted(map(dump,shown)),'review answers')
            c.execute('insert into sample values(?,?,?,?,?,?)',(s['id'],k,pos,len(a),line,H(dump(s).encode()).hex()))
        n+=1
    require(n==count and not todo and next(rows,None) is None and next(reg,None) is None,'incomplete')
    raw.unlink()
    print(k,n,file=sys.stderr,flush=True)

def related(c,live,queue,root,tmp,review):
    old=tmp/'wcall.jsonl'
    new=tmp/'call.jsonl'
    f,archive,member,digest=live.execute("select f,archive,member,sha from file19 where alias='wcall'").fetchone()
    materialize(root,archive,member,old,digest)
    materialize(root,'Genesis-Raw-19.zip','raw/call.jsonl',new,json.loads(review.read('meta/call.json'))['sha256'])
    mapping={i:(j,h,rel,tag) for i,j,h,rel,tag in queue.execute('select * from linked')}
    positions={v[0] for v in mapping.values()}
    original={i:r for i,r in enumerate(records(old)) if i in positions}
    for i,r in enumerate(records(new)):
        if i not in mapping:continue
        j,h,rel,tag=mapping.pop(i)
        ref=original[j]
        found=live.execute('select h from record19 where f=? and pos=?',(f,j)).fetchone()
        require(found is None or found==(h,),'old key')
        anchor='registered' if found else 'raw_only'
        q=r['messages'][0]['content']
        require(ref['messages'][0]['content']==q and fp(q)==h and ref['tools']==r['tools'],'different context')
        require(rel==('same' if r['chosen_response']['content']==ref['messages'][1]['content'] else 'different'),'relation')
        c.execute('insert into related values(?,?,?,?,?,?)',(i,j,h,rel,tag,anchor))
    require(not mapping,'orphan link')

def build(root,out):
    require(not out.exists(),'new destination required')
    with tempfile.TemporaryDirectory(dir=out.parent) as folder:
        tmp=Path(folder)
        base=tmp/'base'
        head=tmp/'head'
        with zipfile.ZipFile(root/'Genesis-Review-19.zip') as review, zipfile.ZipFile(root/'Genesis-Registry-R19.zip') as pack:
            require(checksum(root/'Genesis-Review-19.zip')=='ee7d8aff38b6b991e8c7aeb1f147fc312db3ef41ebaaf126711359c9cb1ff176','review hash')
            require(checksum(root/'Genesis-Registry-R19.zip')=='d065434c82ff38e7827414b7ef286bd98ba59c8ece0813f0c6c8895c3c7236e5','registry hash')
            materialize(root,'Genesis-Registry-v1.zip','genesis19.sqlite',base,BASE)
            materialize(root,'Genesis-Registry-R19.zip','genesis19.sqlite',head,HEAD)
            qpath=tmp/'queue'
            qpath.write_bytes(review.read('data/review19.db'))
            old,live,queue=map(connect,(base,head,qpath))
            db=tmp/'side.db'
            c=sqlite3.connect(db)
            try:
                c.executescript('PRAGMA foreign_keys=ON;'+SCHEMA)
                cases={r['id']:(i,r) for i,r in enumerate(map(json.loads,review.open('review/cases.jsonl')))}
                for lock in json.loads(pack.read('locked.json')):
                    add_source(c,live,queue,pack,review,root,tmp,lock,cases)
                require(not cases,'missing sample')
                related(c,live,queue,root,tmp,review)
                for line,r in enumerate(map(json.loads,review.open('cai.jsonl'))):
                    require(r['train_allowed'] is False,'CAI')
                    c.execute('insert into scenario values(?,?,?,?,?)',(r['id'],line,r['group'],dump(r['section']),H(dump(r).encode()).hex()))
                for tag in ['Registry-v1','Registry-R19','Review-19','Raw-19','Raw-18']:
                    name='Genesis-'+tag+'.zip'
                    c.execute('insert into provenance values(?,?)',(name,checksum(root/name)))
                same_rows(old,live)
                receipt=stats(live)
                require(receipt==json.loads(pack.read('receipt.json'))['counts'] and receipt['training']==0,'stats')
                from review_r19 import verify
                summary=verify(c)
                c.commit()
            finally:
                for dbconn in (old,live,queue,c):dbconn.close()
        os.link(db,out)
        return {'registry':receipt,'review':summary}
if __name__=='__main__':
    os.umask(0o077)
    print(json.dumps(build(*map(Path,sys.argv[1:])),indent=2))
