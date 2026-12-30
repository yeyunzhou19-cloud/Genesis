"""Make a portable private handoff from the selection team's own JSONL."""
import argparse,json,os,zipfile,tempfile,hashlib
from pathlib import Path
from registry19 import require

def pack(src,out,batch,source,revision,split='unknown'):
    require(not out.exists(),'new path required')
    require(all(str(x).strip() for x in [source,revision]),'metadata')
    h=hashlib.sha256()
    count=0
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        file=Path(tmp)/'upload'
        with zipfile.ZipFile(file,'x',zipfile.ZIP_DEFLATED) as z:
            with z.open('rows.jsonl','w') as w,src.open('rb') as raw:
                for count,line in enumerate(raw,1):
                    r=json.loads(line)
                    require(all(isinstance(r.get(k),str) and r[k].strip() for k in ['prompt','answer']),'bad row')
                    require(r.get('train_allowed',False) is False,'approval denied')
                    h.update(line)
                    w.write(line)
            require(count and z.getinfo('rows.jsonl').file_size<=512*1024**2,'empty or oversized batch')
            meta=dict(format='genesis-handoff-1',batch=batch,source=source,revision=revision,
                      split=split,rows=count,sha256=h.hexdigest(),train_allowed=False)
            z.writestr('manifest.json',json.dumps(meta,ensure_ascii=False))
        file.chmod(0o600)
        os.link(file,out)
    return meta

if __name__=='__main__':
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument('src',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('batch')
    p.add_argument('source')
    p.add_argument('revision')
    p.add_argument('--split',choices=['unknown','train','validation','test'],default='unknown')
    print(json.dumps(pack(**vars(p.parse_args())),ensure_ascii=False))
