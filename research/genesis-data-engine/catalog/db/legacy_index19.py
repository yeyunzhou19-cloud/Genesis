"""Build private, checksum-bound row indexes from already selected queues."""
import csv,io,json,hashlib,zipfile,sys,os,shutil,tempfile,struct
from pathlib import Path
from collections import defaultdict
from warehouse import norm
from screen13 import rows,extract

def archive(root,tag):return zipfile.ZipFile(root/('Genesis-'+tag+'.zip'))
def lines(z,name,sep=','):
    with z.open(name) as raw:
        yield from csv.DictReader(io.TextIOWrapper(raw,encoding='utf-8-sig',newline=''),delimiter=sep)
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def specs(root):
    with archive(root,'Review-13') as z:
        for m in json.loads(z.read('manifest13.json')):
            yield (13,m['name'],'Raw-13' if m['name'] in ('belle','coig') else 'Raw-12',m['file'],m['sha256'],m['url'])
    with archive(root,'Pilot-14') as z:
        for name,(repo,rev,path,h) in json.loads(z.read('external.json')).items():
            if name!='dialog':
                yield (14,name,'Data-11','raw/'+name+'.parquet',h,'https://huggingface.co/datasets/'+repo+'/resolve/'+rev+'/'+path)
        yield (14,'scenarios','Pilot-14','scenarios14.jsonl',hashlib.sha256(z.read('scenarios14.jsonl')).hexdigest(),'internal:scenarios14')
    with archive(root,'Queue-17') as z:
        for m in json.loads(z.read('manifest17.json')):
            yield (17,'hermes' if m['name']=='func-calling.json' else 'glaive','Queue-17','raw/'+m['name'],m['sha256'],m['url'])

def picks(root):
    bank=defaultdict(dict)
    with archive(root,'Review-13') as z:
        for r in lines(z,'queue.tsv','\t'):bank[r['source']][int(r['row'])]=(r['stratum'],None)
    with archive(root,'Pilot-14') as z:
        for r in lines(z,'evidence.tsv','\t'):bank[r['source']][int(r['row'])]=(r['check'],None)
        for i,r in enumerate(map(json.loads,z.open('scenarios14.jsonl'))):bank['scenarios'][i]=(r['group'],None)
    with archive(root,'Queue-17') as z:
        for file in ('tools.csv','no_calls.csv'):
            for r in lines(z,file):
                name='hermes' if r['file']=='func-calling.json' else 'glaive'
                bank[name][int(r['row'])]=('no_call' if file=='no_calls.csv' else 'calls_'+r['calls'],bytes.fromhex(r['signature_hash'])[:16] if r.get('signature_hash') else None)
    if sum(map(len,bank.values()))!=800438+64712+160+45663:raise ValueError('queue count')
    return bank

def prompts(path,name):
    if name in ('glaive','hermes'):
        for d in json.loads(path.read_bytes()):
            if name=='glaive':yield d['chat'].partition('USER:')[2].partition('ASSISTANT:')[0]
            else:yield next((x['value'] for x in d['conversations'] if x['from']=='human'),'')
    elif name in ('math','code'):
        import pyarrow.parquet as pq
        for b in pq.ParquetFile(path).iter_batches(columns=['problem' if name=='math' else 'input'],batch_size=512):
            yield from b.column(0).to_pylist()
    elif name=='scenarios':
        with path.open() as f:
            for r in f:yield json.loads(r)['prompt']
    else:
        for r in rows(name,path):
            pair=extract(name,r)
            yield pair[0][0] if pair else ''

def prep(root,work):
    bank=picks(root)
    for _,name,tag,member,h,_ in sorted(specs(root),key=lambda x: x[2] in ('Raw-12','Data-11')):
        out=work/(name+'.bin')
        if out.exists():raise FileExistsError(out)
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            path=Path(tmp)/Path(member).name
            with archive(root,tag) as z,z.open(member) as src,path.open('wb') as f:shutil.copyfileobj(src,f)
            if sha(path)!=h:raise ValueError(name)
            part=Path(tmp)/'result'
            left=bank[name]
            with part.open('xb') as f:
                for i,q in enumerate(prompts(path,name)):
                    if i in left:
                        del left[i]
                        f.write(struct.pack('>I',i)+hashlib.sha256(norm(q).encode()).digest())
            if left:raise ValueError('missing '+name)
            os.link(part,out)
            print(name,i+1,part.stat().st_size//36,flush=True)

if __name__=='__main__':
    os.umask(0o077)
    prep(*map(Path,sys.argv[1:]))
