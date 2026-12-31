"""Private lookup cache. An immutable SQLite segment per ingestion, never an authority on training."""
from __future__ import annotations
import argparse, contextlib, fcntl, hashlib, json, os, sqlite3, tempfile
from pathlib import Path

def check(ok,msg):
    if not ok: raise ValueError(msg)

def sha(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def reader(path):
    db=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
    db.execute('pragma trusted_schema=off')
    db.execute('pragma mmap_size=268435456')
    db.execute('pragma cache_size=-8192')
    return db

DDL="""
CREATE TABLE sources(f INTEGER PRIMARY KEY,alias TEXT UNIQUE NOT NULL,sha TEXT UNIQUE NOT NULL, n INTEGER NOT NULL CHECK(n>0));
CREATE TABLE loc(h BLOB NOT NULL CHECK(typeof(h)='blob' AND length(h)=32),
    f INTEGER NOT NULL REFERENCES sources, pos INTEGER NOT NULL CHECK(typeof(pos)='integer' AND pos>=0),
    PRIMARY KEY(h,f,pos)) WITHOUT ROWID;
"""
def sync_dir(root):
    fd=os.open(root,os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)

def current(root):
    path=root/'catalog.json'
    if not path.exists():return []
    listing=json.loads(path.read_bytes())
    check(isinstance(listing,list),'manifest')
    for row in listing:
        key=row['sha']
        check(len(key)==64 and all(ch in '0123456789abcdef' for ch in key),'segment name')
    return listing

class Index:
    def __init__(self,root,verify=False):
        self.dbs=[]
        self.sources={}
        self.entries=current(root)
        self.count=0
        hashes=set()
        try:
            for rec in self.entries:
                path=root/(rec['sha']+'.sqlite')
                check(not path.is_symlink() and path.stat().st_size==rec['bytes'],'segment length')
                if verify:check(sha(path)==rec['sha'],'segment digest')
                db=reader(path)
                self.dbs.append(db)
                n=0
                for f,name,key,size in db.execute('select * from sources'):
                    check(name not in self.sources and key not in hashes,'overlapping segments')
                    self.sources[name]=(key,size)
                    hashes.add(key)
                    n+=size
                check(rec['rows']==n,'segment totals')
                self.count+=n
                if verify:
                    check(db.execute('pragma integrity_check').fetchall()==[('ok',)],'integrity')
                    check(not db.execute('pragma foreign_key_check').fetchone(),'orphan')
                    check(db.execute('select count(*) from loc').fetchone()[0]==n,'row count')
        except BaseException:
            self.close()
            raise
    def find(self,h):
        check(isinstance(h,bytes) and len(h)==32,'hash length')
        return [(a,p) for db in self.dbs for a,p in db.execute(
            'select alias,pos from loc join sources using(f) where h=?',(h,))]
    def close(self):
        for db in self.dbs:db.close()
    def __enter__(self):return self
    def __exit__(self,*exc):self.close()

def append(root,sources,rows):
    """Sources are (integer ID, immutable alias, raw sha256, index count).
    Rows must be in strictly increasing (f,pos) order. Publish only after the count checks."""
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (root/'.writer').open('a') as lock,tempfile.TemporaryDirectory(dir=root) as folder:
        fcntl.flock(lock,fcntl.LOCK_EX)
        with Index(root) as prev:
            keys={v[0] for v in prev.sources.values()}
            check(sources and all(a not in prev.sources and k not in keys for _,a,k,n in sources),'source already indexed')
            entries=prev.entries
        tmp=Path(folder)/'index'
        db=sqlite3.connect(tmp)
        expected={i:n for i,_,_,n in sources}
        counts=dict.fromkeys(expected,0)
        def stream():
            last=(-1,-1)
            for f,pos,h in rows:
                check((f,pos)>last and f in counts,'repeated or unordered address')
                counts[f]+=1
                last=f,pos
                yield h,f,pos
        try:
            db.executescript('PRAGMA foreign_keys=ON; PRAGMA cache_size=-140000;'+DDL)
            db.executemany('insert into sources values(?,?,?,?)',sources)
            db.executemany('insert into loc values(?,?,?)',stream())
            check(counts==expected,'incomplete batch')
            db.commit()
        finally:db.close()
        tmp.chmod(0o600)
        key=sha(tmp)
        rec=dict(sha=key,bytes=tmp.stat().st_size,rows=sum(expected.values()))
        target=root/(key+'.sqlite')
        if target.exists():check(not target.is_symlink() and sha(target)==key,'orphan collision')
        else:os.link(tmp,target)
        sync_dir(root)
        manifest=Path(folder)/'catalog.json'
        with manifest.open('x') as fp:
            json.dump(entries+[rec],fp,indent=2)
            fp.flush()
            os.fsync(fp.fileno())
        os.replace(manifest,root/'catalog.json')
        sync_dir(root)
        return rec

def ingest(root,registry):
    with contextlib.closing(reader(registry)) as db,Index(root) as idx:
        db.execute('begin')
        check(not db.execute('select 1 from training limit 1').fetchone(),'expected closed registry')
        sources=[]
        missing=set(idx.sources)
        for f,a,key,n in db.execute('select f,alias,sha,count(*) from file19 join record19 using(f) group by f order by f'):
            if a in idx.sources:
                check(idx.sources[a]==(key,n),'remapped source')
                missing.remove(a)
            else:sources.append((f,a,key,n))
        check(not missing,'stale registry')
        if not sources:return {'added':0,'total':idx.count}
        rows=(row for f,*_ in sources for row in db.execute('select f,pos,h from record19 where f=? order by pos',(f,)))
        rec=append(root,sources,rows)
        return {'added':rec['rows'],'total':idx.count+rec['rows'],'segment':rec}

def main():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument('directory',type=Path)
    cmd=p.add_subparsers(dest='cmd',required=True)
    cmd.add_parser('add').add_argument('registry',type=Path)
    cmd.add_parser('verify')
    cmd.add_parser('find').add_argument('digest')
    args=p.parse_args()
    if args.cmd=='add':return ingest(args.directory,args.registry)
    with Index(args.directory,True) as idx:
        check(idx.count>0,'empty index')
        if args.cmd=='find':return idx.find(bytes.fromhex(args.digest))
        return {'rows':idx.count,'sources':len(idx.sources),'segments':len(idx.entries)}
if __name__=='__main__':print(json.dumps(main()))
