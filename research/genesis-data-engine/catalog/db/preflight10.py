"""Read-only deployment checks run as the worker account."""
import json,os,shutil,sys
from pathlib import Path
from vault09 import verify

ROOT=Path(__file__).resolve().parent


def check(store,raw,mount):
    errors=[]
    def require(ok,msg):
        if not ok: errors.append(msg)
    def private(path):
        return (path.is_dir() and not path.is_symlink() and
                not (path.stat().st_mode & 0o077) and os.access(path,os.W_OK|os.X_OK))
    require(sys.version_info>=(3,11),'Python 3.11+ required')
    require(private(store),'store must be private and writable')
    require(mount.is_mount(),'backup is not mounted')
    target=mount/'store'
    require(private(target),'initialize private backup store first')
    if store.is_dir() and mount.is_dir():
        require(store.stat().st_dev!=mount.stat().st_dev,'backup shares store filesystem')
    try:
        key=(store/'CURRENT').read_text().strip()
        path,_=verify(store,key)
        for directory,copies in ((store,3),(target,2)):
            if directory.is_dir():
                require(shutil.disk_usage(directory).free>path.stat().st_size*copies,
                        'insufficient snapshot headroom: '+str(directory))
    except Exception as exc:
        errors.append('current snapshot unavailable: '+type(exc).__name__)
    for tag in json.loads((ROOT/'external.json').read_text()):
        file=raw/(tag+'.parquet')
        require(file.is_file() and not file.is_symlink() and os.access(file,os.R_OK)
                and file.stat().st_size>0,'missing or unreadable shard: '+tag)
    return errors


if __name__=='__main__':
    errors=check(Path('/srv/genesis/store'),Path('/srv/genesis/raw'),Path('/mnt/genesis-backup'))
    try:
        import batch08
    except (ImportError,OSError) as exc:
        errors.append('batch08 dependency unavailable: '+str(exc))
    print(json.dumps(dict(ready=not errors,errors=errors)))
    sys.exit(int(bool(errors)))
