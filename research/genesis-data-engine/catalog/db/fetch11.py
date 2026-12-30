"""Rebuild the seven pinned raw files, without enabling training."""
from pathlib import Path
import hashlib,json,os,subprocess,sys,tempfile

ROOT=Path(__file__).resolve().parent

def entries():
    for key,(src,rev,path,sha) in json.loads((ROOT/'external.json').read_text()).items():
        yield key+'.parquet',f'https://huggingface.co/datasets/{src}/resolve/{rev}/{path}',sha
    for item in json.loads((ROOT/'extras11.json').read_text()):
        src=item['id'][7:]
        name=src.replace('/','-')+'-'+Path(item['path']).name
        yield name,f"https://raw.githubusercontent.com/{src}/{item['revision']}/{item['path']}",item['sha256']

def verify(path,sha):
    with path.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=sha: raise ValueError(path.name)

if __name__=='__main__':
    os.umask(0o077)
    raw=Path(sys.argv[1])
    raw.mkdir(exist_ok=True)
    for name,url,sha in entries():
        dest=raw/name
        if not dest.exists():
            with tempfile.TemporaryDirectory(dir=raw) as tmp:
                part=Path(tmp)/'file'
                subprocess.run(['curl','-fsSL','--proto','=https','--max-time','600','--retry','2','--max-filesize','200000000','-o',str(part),url],check=True)
                verify(part,sha)
                os.link(part,dest)
        verify(dest,sha)
        print(name,dest.stat().st_size)
