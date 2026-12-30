"""Bridge the selected queues and imported evidence. Never executes files in a ZIP."""
from registry19 import enforce_policy,snapshot,require,DDL,INDEXES,materialize,connect
from legacy_index19 import archive,lines,picks,specs,sha,prep
from warehouse import dump,digest
from pathlib import Path
import hashlib,json,os,sys,tempfile,struct,zipfile,csv,io

BASE='6c25b79e9f45c2e33483891c2a819572a97914a6d6731ee6fe0bbd4a7ef41850'
QUEUE='e6b7845babc630a90de17e10766d385453f25b00543c20b8db3b6a0f31eb39a8'
TAGS={13:'Review-13',14:'Pilot-14',17:'Queue-17',18:'Review-18'}
def filename(tag):return 'Genesis-'+tag+'.zip'
def pack(db,n,name,tag,member,h,url,split,count):
    return db.execute('insert into file19 values(null,?,?,?,?,?,?,?,?)',
        (str(n),name,filename(tag),member,h,url,split,count)).lastrowid

def legacy(db,root,work,ref):
    selected=picks(root)
    counts=dict(chat=85344,aya=202362,thinking=1000,belle=519255,coig=44694,
                code=100000,math=72441,scenarios=160,hermes=1893,glaive=112960)
    for n,name,tag,member,h,url in specs(root):
        split='train' if n!=17 and name not in ('scenarios','coig','belle') else 'unknown'
        f=ref[name]=pack(db,n,name,tag,member,h,url,split,counts[name])
        lookup=selected.pop(name)
        def batch():
            for pos,key in struct.iter_unpack('>I32s',(work/(name+'.bin')).read_bytes()):
                label,group=lookup.pop(pos)
                state='hold' if split!='train' else ('open' if label=='open_multi' else 'pending')
                if name=='scenarios':group=bytes.fromhex(digest(label))[:16]
                yield f,pos,key,group,label,state
        db.executemany('insert into record19 values(?,?,?,?,?,?)',batch())
        require(not lookup,'incomplete '+name)

def recent(db,root,work,ref):
    src=connect(work/'db18')
    with archive(root,'Review-18') as z:
        report=json.loads(z.read('review.json'))
        require(src.execute('pragma integrity_check').fetchone()==('ok',),'review.db')
        for name,total,done,m in src.execute('select source,cursor,done,manifest from jobs order by source'):
            meta=json.loads(m)
            require(done==1 and meta==json.loads(z.read('meta/'+name+'.json')) and meta['train_allowed'] is False,'manifest '+name)
            require(total==report['rows'][name]['total'],'progress')
            tag='Long-18' if name in ('long','slong') else 'Raw-18'
            member='raw/'+meta['file']
            with archive(root,tag) as raw,raw.open(member) as fp:
                require(hashlib.file_digest(fp,'sha256').hexdigest()==meta['sha256']==meta['lfs'],'raw '+name)
            url=meta['url']+'/resolve/'+meta['revision']+'/'+meta['path']
            split=meta['split']
            f=ref[name]=pack(db,18,name,tag,member,meta['sha256'],url,split,total)
            state='pending' if split=='train' else 'hold'
            before=db.total_changes
            db.executemany('insert into record19 values(?,?,?,?,?,?)',
                src.execute('select ?,rownum,h,cluster,signal,? from queue where source=? order by rownum',(f,state,name)))
            require(db.total_changes-before==report['rows'][name]['counts']['keep'],'row mismatch')
        require(len(ref)==24,'missing source')
        for r in lines(z,'clarify.csv'):
            pos=int(r['wcall_row'])
            require(db.execute('select h,cluster from record19 where f=? and pos=?',(ref['wcall'],pos)).fetchone()==
                    (bytes.fromhex(r['hash']),bytes.fromhex(r['tool_set'])),'clarify')
            db.execute('insert into evidence19 values(?,?,?,?)',(ref['wcall'],pos,'clarify','review'))
        for r in map(json.loads,z.open('sample.jsonl')):
            require(db.execute('select h from record19 where f=? and pos=?',(ref['wcall'],r['row'])).fetchone()==(bytes.fromhex(r['h']),),'sample')
            db.execute('insert into evidence19 values(?,?,?,?)',(ref['wcall'],r['row'],'sample18','unreviewed'))
    src.close()

def evidence(db,root,ref):
    with archive(root,'Pilot-14') as z:
        original={r['id']:i for i,r in enumerate(map(json.loads,z.open('scenarios14.jsonl')))}
        pilot={r['key']:digest(dump(r)) for r in map(json.loads,z.open('pilot14.jsonl'))}
    with archive(root,'Audit-16') as z:
        for r in list(csv.reader(io.TextIOWrapper(z.open('priority16.csv'),encoding='utf-8-sig')))[1:]:
            priority,k,h,area,first,last,flags=r
            require(pilot.pop(k)==h,'pilot digest')
            detail=dump(dict(priority=int(priority),sha=h,area=area,first=first,last=last,flags=flags))
            if k in original:name,pos='scenarios',original[k]
            elif k.startswith(('seed:','thinking04:')):
                db.execute('insert into existing19 values(?,?,?)',(k,int(priority),detail))
                continue
            else:name,pos=k.split(':')
            db.execute('insert into evidence19 values(?,?,?,?)',(ref[name],int(pos),'pilot16',detail))
        require(not pilot,'missing review')
    with archive(root,'Queue-17') as z:
        for src,kind,sep in [('structural.csv','static17',','),('runs.tsv','run17','\t')]:
            db.executemany('insert into evidence19 values(?,?,?,?)',((ref['code'],int(r['row']),kind,dump(r)) for r in lines(z,src,sep)))
        row=json.loads(z.read('retry.json'))
        db.execute('insert into evidence19 values(?,?,?,?)',(ref['code'],row['row'],'retry17',dump(row)))

def merge(db,root,work):
    db.executescript(DDL)
    for n,tag in TAGS.items():
        db.execute('insert into batch19 values(?,?,?)',(str(n),sha(root/filename(tag)),filename(tag)))
    ref={}
    legacy(db,root,work,ref)
    recent(db,root,work,ref)
    evidence(db,root,ref)
    print('references linked',file=sys.stderr,flush=True)
    db.executescript(INDEXES)
    db.execute("""UPDATE record19 SET state='conflict' WHERE state='pending' AND
        (f,pos) IN (SELECT f,pos FROM record19 WHERE h IN
        (SELECT h FROM record19 GROUP BY h HAVING count(*)>1))""")
    for (key,) in db.execute('select distinct prompt_hash from item').fetchall():
        h=bytes.fromhex(key)
        db.execute("update record19 set state='conflict' where substr(h,1,8)=? and h=? and state='pending'",(h[:8],h))
    require(db.execute("select count(*) from record19").fetchone()==(1497708,),'total')
    enforce_policy(db)
    db.execute('pragma user_version=19')

def main(root,new,work):
    require(sha(work/'db12')==BASE and sha(work/'db18')==QUEUE,'snapshot checksum')
    return snapshot(work/'db12',new,lambda db:merge(db,root,work))
if __name__=='__main__':
    os.umask(0o077)
    root,new=map(Path,sys.argv[1:])
    with tempfile.TemporaryDirectory(dir=new.parent) as folder:
        work=Path(folder)
        materialize(root,filename('Data-12'),'genesis12.sqlite',work/'db12',BASE)
        materialize(root,filename('Review-18'),'review.db',work/'db18',QUEUE)
        prep(root,work)
        print(json.dumps(main(root,new,work),indent=2))
