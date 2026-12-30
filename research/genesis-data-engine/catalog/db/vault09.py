"""Linux CPU snapshot store. All sources are trusted, closed SQLite files."""
import argparse,fcntl,hashlib,json,os,re,shutil,sqlite3,tempfile
from pathlib import Path


def checksum(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def inspect(path):
    if path.is_symlink() or not path.is_file() or any(Path(str(path)+s).exists() for s in ('-wal','-journal','-shm')):
        raise ValueError('requires closed standalone file')
    db=sqlite3.connect(path.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
    try:
        db.execute('pragma trusted_schema=off')
        if db.execute('pragma integrity_check').fetchall()!=[('ok',)] or db.execute('pragma foreign_key_check').fetchone():
            raise ValueError('integrity')
        counts=dict(db.execute('select purpose,count(*) from item group by purpose'))
        if counts.get('protected')!=456 or db.execute('select 1 from training limit 1').fetchone():
            raise ValueError('protection')
        if db.execute("select count(*) from item where purpose='candidate' and artifact='general07'").fetchone()[0]!=40:
            raise ValueError('round 07 required')
        if db.execute("select 1 from item i left join audit04 a on i.id=a.id where i.purpose='candidate' and a.id is null").fetchone():
            raise ValueError('missing audit')
        return counts
    finally:
        db.close()


def verify(root,key):
    if not re.fullmatch('[0-9a-f]{64}',key): raise ValueError('invalid snapshot id')
    path=root/(key+'.sqlite')
    if checksum(path)!=key: raise ValueError('checksum')
    return path,inspect(path)


def syncdir(root):
    fd=os.open(root,os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)


def publish(root,source,expected=None):
    inspect(source)
    key=checksum(source)
    if expected is not None and expected!=key: raise ValueError('unexpected source')
    dest=root/(key+'.sqlite')
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        if not dest.exists():
            staged=Path(tmp)/'copy'
            shutil.copyfile(source,staged)
            staged.chmod(0o400)
            with staged.open('rb') as f: os.fsync(f.fileno())
            if checksum(staged)!=key: raise ValueError('changed during copy')
            inspect(staged)
            os.link(staged,dest)
            syncdir(root)
        _,counts=verify(root,key)
        pointer=Path(tmp)/'next'
        with pointer.open('x') as f:
            f.write(key+'\n')
            f.flush()
            os.fsync(f.fileno())
        os.replace(pointer,root/'CURRENT')
        syncdir(root)
    return dict(snapshot=key,**counts)


def run(root,action,arg=None,limit=500):
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    if root.is_symlink() or root.stat().st_mode&0o077: raise ValueError('private store required')
    with (root/'.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        pointer=root/'CURRENT'
        if action=='init':
            if pointer.exists(): raise FileExistsError('already initialized')
            return publish(root,Path(arg))
        if action=='activate':
            src,_=verify(root,arg)
            return publish(root,src,arg)
        key=pointer.read_text().strip()
        src,counts=verify(root,key)
        if action=='status': return dict(snapshot=key,**counts)
        if action=='backup':
            target=Path(arg)
            if target.resolve()==root.resolve(): raise ValueError('same destination')
            target.mkdir(mode=0o700,parents=True,exist_ok=True)
            if target.is_symlink() or target.stat().st_mode&0o077: raise ValueError('private backup required')
            with (target/'.lock').open('a') as other:
                fcntl.flock(other,fcntl.LOCK_EX|fcntl.LOCK_NB)
                return publish(target,src,key)
        if action!='tick': raise ValueError(action)
        from batch08 import run as ingest,ROOT
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            new=Path(tmp)/'candidate.sqlite'
            try:
                info=ingest(src,new,Path(arg),limit,json.loads((ROOT/'external.json').read_text()))
            except ValueError as err:
                if str(err)!='no new candidates': raise
                return dict(snapshot=key,changed=False,**counts)
            return dict(**publish(root,new),changed=True,intake=info['intake'])


if __name__=='__main__':
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('action',choices=['init','status','backup','activate','tick'])
    p.add_argument('arg',nargs='?')
    p.add_argument('--limit',type=int,default=500)
    args=p.parse_args()
    if args.action!='status' and not args.arg: p.error('missing input')
    print(json.dumps(run(**vars(args)),sort_keys=True))
