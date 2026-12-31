"""Bind quality signals to private R19 without changing the registry, approval state or prior reviews."""
from __future__ import annotations
import argparse,collections,contextlib,csv,hashlib,io,json,os,re,sqlite3,tempfile,unicodedata,zipfile
from pathlib import Path
from lookup_index import Index,reader,sha,check,sync_dir

LOCK={
 'Genesis-Registry-R19.zip':'d065434c82ff38e7827414b7ef286bd98ba59c8ece0813f0c6c8895c3c7236e5',
 'Genesis-ReviewDB-R19.zip':'abd8f084e6421d31044c4e16ebd8df9ef45c7f23fde6f337506347e5ddaca592',
 'Genesis-Quality-20.zip':'c11228d01c515d6ff309c31323dce35f6196d53c60809066dbeecc7e844c0112',
 'Genesis-Evidence-21.zip':'0be09c596421c34986f095100d29a69e2aa5cc3d96ef212229df40fe5968d2b0'}
BASE='f8769f9dd7660892a133f49f99359e965531631497ffa82187485c4ca96ed204'
REVIEW='29a5512b02b932b7b285878090372e1eb1456edea9ba5cd37c57ada0daa68522'
ALIAS='in-G19-zh'
SCHEMA="""
CREATE TABLE receipt(name TEXT PRIMARY KEY,digest TEXT NOT NULL);
CREATE TABLE zh(pos INTEGER PRIMARY KEY,raw_line INTEGER NOT NULL UNIQUE,prompt_sha BLOB NOT NULL,
 raw_sha BLOB NOT NULL,group_hint BLOB NOT NULL,signal TEXT NOT NULL,reason20 TEXT NOT NULL,
 address_hint INTEGER NOT NULL CHECK(address_hint IN(0,1)));
CREATE INDEX zh_groups ON zh(group_hint);
CREATE TABLE nearest(pos INTEGER PRIMARY KEY REFERENCES zh,peer INTEGER NOT NULL REFERENCES zh,
 score REAL NOT NULL CHECK(score BETWEEN -1 AND 1), guard_score REAL NOT NULL CHECK(guard_score BETWEEN -1 AND 1),
 status TEXT NOT NULL, CHECK(pos<>peer));
CREATE TABLE probe(pos INTEGER PRIMARY KEY REFERENCES nearest,start INTEGER NOT NULL,stop INTEGER NOT NULL,
 answer_sha BLOB NOT NULL,CHECK(start>=0 AND stop>start));
CREATE TABLE pair(origin INTEGER PRIMARY KEY,grp BLOB NOT NULL,label INTEGER NOT NULL CHECK(label IN(0,1)),
 lhs BLOB NOT NULL,rhs BLOB NOT NULL,CHECK(lhs<rhs),UNIQUE(lhs,rhs));
CREATE INDEX pair_groups ON pair(grp);
CREATE TABLE overlaps(endpoint BLOB NOT NULL,alias TEXT NOT NULL,pos INTEGER NOT NULL,PRIMARY KEY(endpoint,alias,pos)) WITHOUT ROWID;
CREATE TABLE pair_source(id TEXT PRIMARY KEY,revision TEXT,license_label TEXT,sha TEXT);
CREATE VIEW triage AS
 SELECT z.group_hint AS gid,count(*) AS members,max(address_hint) AS privacy,
 max(signal='annotation_difference') AS mismatch,
 max(coalesce(status='meaning_review',0)) AS meaning,max(coalesce(status='pair_review',0)) AS similar,
 CASE WHEN max(address_hint) THEN 1 WHEN max(signal='annotation_difference') THEN 2
 WHEN max(coalesce(status='meaning_review',0)) THEN 3
 WHEN max(coalesce(status='pair_review',0)) THEN 4 ELSE 5 END AS priority
 FROM zh z LEFT JOIN nearest USING(pos) GROUP BY z.group_hint;
CREATE VIEW worklist AS SELECT z.pos,z.raw_line,lower(hex(t.gid)) AS group_id,t.priority,t.privacy,
 t.mismatch,t.meaning,t.similar,z.reason20,z.signal,n.peer,EXISTS(SELECT 1 FROM probe p WHERE p.pos=z.pos) AS derived_probe,0 AS train_allowed
 FROM zh z JOIN triage t ON t.gid=z.group_hint LEFT JOIN nearest n USING(pos) WHERE t.priority<5;
CREATE VIEW quarantine AS SELECT origin,lower(hex(grp)) AS group_id,label,0 AS train_allowed FROM pair;
CREATE VIEW training AS SELECT * FROM zh WHERE 0;
"""
def raw_hash(s):return hashlib.sha256(s.encode()).digest()
def key(s):return raw_hash(re.sub(r'[^\w]+','',unicodedata.normalize('NFKC',s).casefold()))
def lines(z,n):
    with z.open(n) as src:yield from map(json.loads,src)
def csv_rows(z,n):
    with z.open(n) as src:yield from csv.DictReader(io.TextIOWrapper(src,encoding='utf-8-sig',newline=''))
def unique(items,k):
    out={}
    for r in items:
        check(r[k] not in out,'duplicate record')
        out[r[k]]=r
    return out

def attach_zh(db,reg,review,registry_zip,quality,evidence):
    pending={i:h for i,h in reg.execute("""select pos,h from record19 join file19 using(f)
                    where alias=? and state='pending'""",(ALIAS,))}
    reviewed={i:(j,h) for i,j,h in review.execute("select pos,raw_line,h from origin where src='zh' and state='pending'")}
    check(len(reviewed)==len(pending)==4496,'registry coverage')
    audit=json.loads(quality.read('audit.json'))
    flags=dict(audit['rows'])
    check(len(flags)==len(audit['rows']) and collections.Counter(flags.values())==audit['summary'],'audit')
    hints=unique(lines(evidence,'evidence.jsonl'),'pos')
    probes=unique(lines(quality,'probe.jsonl'),'pos')
    spans=[]
    with zipfile.ZipFile(io.BytesIO(registry_zip.read('G19-zh.zip'))) as z:
        for i,r in enumerate(lines(z,'rows.jsonl')):
            e=hints.pop(i)
            q=r['prompt']
            h=key(q)
            j=r['source_line']
            check(reviewed.pop(i)==(j,h) and pending.pop(i)==h,'registry binding')
            check(r['train_allowed'] is False and e['train_allowed'] is False,'unexpected permission')
            check(e['alias']==ALIAS and e['source_line']==j and e['prompt_sha']==raw_hash(q).hex(),'source binding')
            group=bytes.fromhex(e['group_hint'])
            check(len(group)==32 and type(e['address_hint']) is bool,'group')
            db.execute('insert into zh values(?,?,?,?,?,?,?,?)',(i,j,h,raw_hash(q),group,e['signal'],flags.pop(i),e['address_hint']))
            f=probes.pop(i,None)
            check(e['probe_verified'] is bool(f),'probe flag')
            if f:
                sentence=q.rsplit('\n\n',1)[-1]
                a,b=f['start'],f['end']
                user,assistant=f['messages']
                check(f['source']==ALIAS and f['original_row']==j and f['purpose']=='dry_run_only'
                      and f['train_allowed'] is False and 0<=a<b<=len(sentence),'fixture')
                check(user['content'].split('\n',1)[1]==sentence and assistant['content']==sentence[a:b]
                      and raw_hash(sentence[a:b]).hex()==f['group'],'span mismatch')
                spans.append((i,a,b,bytes.fromhex(f['group'])))
    check(not any([flags,hints,pending,reviewed,probes]),'unmatched positions')
    for row in csv_rows(quality,'similarity.csv'):
        db.execute('insert into nearest values(?,?,?,?,?)',(int(row['G19_pos']),int(row['nearest_G19_pos']),
                   float(row['within_sample']),float(row['max_protected']),row['status']))
    db.executemany('insert into probe values(?,?,?,?)',spans)
    expected={(int(r['pos']),int(r['source_line']),r['group_hint'],r['reason']) for r in csv_rows(evidence,'priority.csv')}
    actual=set(db.execute("""SELECT pos,raw_line,lower(hex(group_hint)),CASE WHEN address_hint THEN 'address' ELSE signal END
                FROM zh WHERE address_hint OR signal='annotation_difference'"""))
    check(expected==actual,'wrong priority mapping')

def attach_pairs(db,quality,idx,old):
    import pyarrow.parquet as pq
    meta=json.loads(quality.read('source.json'))
    def rows(split):
        filename=split+'.parquet'
        buf=quality.read(filename)
        src=next(m for m in meta['siblings'] if m['rfilename'].startswith('zh/'+split+'-'))
        check(hashlib.sha256(buf).hexdigest()==src['lfs']['sha256'],'parquet checksum')
        for b in pq.ParquetFile(io.BytesIO(buf)).iter_batches(batch_size=512):
            yield from b.to_pylist()
    source=next(m for m in meta['siblings'] if m['rfilename'].startswith('zh/train-'))
    check('license:other' in meta['tags'],'license changed')
    db.execute('insert into pair_source values(?,?,?,?)',(meta['id'],meta['sha'],'other',source['lfs']['sha256']))
    def endpoints(r):return sorted((key(r['sentence1']),key(r['sentence2'])))
    guards={h for split in ('test','validation') for r in rows(split) for h in endpoints(r)}
    legacy={bytes.fromhex(x) for x, in old.execute("select prompt_hash from item where purpose='protected'")}
    guards.update(legacy)
    pairs=unique(lines(quality,'pairs.jsonl'),'row')
    groups={}
    for i,r in enumerate(rows('train')):
        e=pairs.pop(i,None)
        if e is None:continue
        a,b=endpoints(r)
        check(e['train_allowed'] is False and e['label']==r['label'] and {a,b}.isdisjoint(guards),'guard or label')
        g=bytes.fromhex(e['group'])
        for h in (a,b):
            check(groups.setdefault(h,g)==g,'split component')
        db.execute('insert into pair values(?,?,?,?,?)',(i,g,e['label'],a,b))
    check(not pairs and i+1==49401,'pair coverage')
    db.executemany('insert into overlaps values(?,?,?)',((h,alias,pos) for h in groups for alias,pos in idx.find(h)))
    for digest in old.execute("select distinct prompt_hash from item where purpose='candidate'"):
        h=bytes.fromhex(digest[0])
        if h in groups:db.execute('insert into overlaps values(?,?,?)',(h,'legacy-candidate',-1))


def verify(db):
    check(db.execute('pragma integrity_check').fetchall()==[('ok',)] and not db.execute('pragma foreign_key_check').fetchone(),'integrity')
    check(dict(db.execute('select * from receipt'))==LOCK,'source version')
    def scalar(sql):return db.execute(sql).fetchone()[0]
    counts={name:scalar('select count(*) from '+name) for name in
            ['zh','nearest','probe','triage','pair','overlaps','training']}
    check([counts[k] for k in ['zh','nearest','probe','triage','pair','training']]==[4496,512,477,2491,42032,0],'totals')
    check(not scalar("""select count(*) from nearest n left join probe p using(pos)
                          where (n.status='probe')<>(p.pos is not null)"""),'probe classification')
    check(not scalar("""select count(*) from (select h from (select lhs h,grp from pair union all select rhs,grp from pair)
                    group by h having count(distinct grp)>1)"""),'split groups')
    counts.update(derived_priority=scalar("select sum(derived_probe) from worklist"),
        unique_pair_endpoints=scalar("select count(*) from (select lhs from pair union select rhs from pair)"),
        pair_groups=scalar('select count(distinct grp) from pair'),
        pair_endpoints_matching=scalar('select count(distinct endpoint) from overlaps'),
        probe_with_peer=scalar("select count(*) from probe join zh using(pos) where signal<>'singleton'"),
        priority_groups=dict(db.execute('select priority,count(*) from triage group by priority')),
        priority_rows=dict(db.execute('select priority,count(*) from worklist group by priority')))
    check(counts['pair_groups']==10116 and counts['probe_with_peer']==424,'group totals')
    return counts

def build(root,cache,out):
    check(not out.exists(),'refusing to overwrite')
    for name,digest in LOCK.items():check(sha(root/name)==digest,'input version '+name)
    with tempfile.TemporaryDirectory(dir=out.parent) as d,contextlib.ExitStack() as stack:
        p=Path(d)
        regzip,revzip,q,e=[stack.enter_context(zipfile.ZipFile(root/name)) for name in LOCK]
        def load(z,name,expected):
            x=p/name
            with z.open(name) as src,x.open('xb') as dest:
                import shutil
                shutil.copyfileobj(src,dest)
            check(sha(x)==expected,'snapshot digest')
            return stack.enter_context(contextlib.closing(reader(x)))
        reg=load(regzip,'genesis19.sqlite',BASE)
        review=load(revzip,'review.sqlite',REVIEW)
        idx=stack.enter_context(Index(cache,True))
        check(idx.sources=={a:(h,n) for a,h,n in reg.execute(
            'select alias,sha,count(*) from file19 join record19 using(f) group by f')},'index does not match registry')
        target=p/'audit.sqlite'
        with contextlib.closing(sqlite3.connect(target)) as db:
            db.executescript('PRAGMA foreign_keys=ON;'+SCHEMA)
            db.executemany('insert into receipt values(?,?)',LOCK.items())
            attach_zh(db,reg,review,regzip,q,e)
            attach_pairs(db,q,idx,reg)
            report=verify(db)
            db.commit()
        target.chmod(0o600)
        os.link(target,out)
        sync_dir(out.parent)
        return report

def check_plan(db,path):
    """Reject a proposed partition that separates related records. No export is performed."""
    seen=set()
    groups={}
    with path.open(encoding='utf-8-sig',newline='') as f:
        rows=csv.reader(f,strict=True)
        check(next(rows,None)==['dataset','pos','bucket'],'plan header')
        for name,line,bucket in rows:
            check(name in {'zh','probe','pair'} and line.isascii() and line.isdecimal()
                  and bucket in {'A','B','C'},'bad entry')
            pos=int(line)
            check((name,pos) not in seen,'duplicate locator')
            seen.add((name,pos))
            sql={'zh':'select group_hint from zh where pos=?',
                 'probe':'select group_hint from probe join zh using(pos) where pos=?',
                 'pair':'select grp from pair where origin=?'}[name]
            row=db.execute(sql,(pos,)).fetchone()
            check(row,'unknown position')
            group=('pair' if name=='pair' else 'zh',row[0])
            check(groups.setdefault(group,bucket)==bucket,'group crosses partitions')
    check(seen,'empty plan')
    return dict(checked=len(seen),groups=len(groups),train_allowed=False)

def run():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument('db',type=Path)
    sub=p.add_subparsers(dest='cmd',required=True)
    a=sub.add_parser('build')
    a.add_argument('private',type=Path)
    a.add_argument('cache',type=Path)
    sub.add_parser('verify')
    sub.add_parser('worklist')
    sub.add_parser('group').add_argument('pos',type=int)
    sub.add_parser('check-plan').add_argument('plan',type=Path)
    a=p.parse_args()
    if a.cmd=='build':return build(a.private,a.cache,a.db)
    with contextlib.closing(reader(a.db)) as db:
        result=verify(db)
        if a.cmd=='verify':return result
        if a.cmd=='check-plan':return check_plan(db,a.plan)
        db.row_factory=sqlite3.Row
        if a.cmd=='worklist':return [dict(x) for x in db.execute('select * from worklist order by priority,group_id,pos')]
        rows=db.execute("""select pos,raw_line,signal,reason20,address_hint,lower(hex(group_hint)) as group_id,
            0 as train_allowed from zh where group_hint=(select group_hint from zh where pos=?) order by pos""",(a.pos,))
        result=[dict(x) for x in rows]
        check(result,'unknown position')
        return result

if __name__=='__main__':print(json.dumps(run(),indent=2))
