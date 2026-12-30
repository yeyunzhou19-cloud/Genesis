import json,hashlib,sys,subprocess,tempfile,os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

def stage(r):
    k=r['id']
    if r['gated'] or r['status']!='hold': raise ValueError(k)
    path=r['train_examples'][0]
    url=f"https://huggingface.co/datasets/{k}/resolve/{r['revision']}/{path}"
    dest=Path(sys.argv[1])/(k.split('/')[-1]+'.parquet')
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        file=Path(tmp)/'data'
        subprocess.run(['curl','-fsSL','--proto','=https','--max-time','100','--max-filesize','350000000','--retry','1','-o',str(file),url],check=True)
        import pyarrow.parquet as pq
        data=pq.ParquetFile(file)
        with file.open('rb') as f: sha=hashlib.file_digest(f,'sha256').hexdigest()
        os.link(file,dest)
        return dict(source=k,url=url,sha256=sha,rows=data.metadata.num_rows,columns=data.schema_arrow.names,train_allowed=False)

if __name__=='__main__':
    os.umask(0o077)
    rows=json.loads(Path(__file__).with_name('inventory11.json').read_text())
    with ThreadPoolExecutor(3) as pool:
        jobs=[pool.submit(stage,r) for r in rows if r['id'] in ('CohereForAI/aya_dataset','HuggingFaceH4/Multilingual-Thinking','HuggingFaceH4/ultrachat_200k')]
        for j in jobs:
            try: print(json.dumps(j.result()),flush=True)
            except Exception as e: print(str(e),file=sys.stderr)
