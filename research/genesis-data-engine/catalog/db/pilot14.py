"""Draw a private non-training review pilot. No raw samples in Git."""
import csv,hashlib,json,os,random,sqlite3,sys
from collections import Counter,defaultdict
from pathlib import Path
import pyarrow.parquet as pq
from screen13 import rows,extract,check
from warehouse import dump,digest

ROOT=Path(__file__).resolve().parent
TARGETS=json.loads((ROOT/'targets14.json').read_text())
AREAS=list(TARGETS)
HEADER=['编号','内容摘要','主方向','审核人','事实与解法','指令符合','授权依据','隐私检查','泄漏检查','结论','理由']

def verify(path,sha):
    with path.open('rb') as fp:
        if hashlib.file_digest(fp,'sha256').hexdigest()!=sha: raise ValueError(path.name)

def make(db,base,raw,queue,folder):
    rng=random.Random(1401)
    bank=defaultdict(list)
    con=sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)
    protected={h for h, in con.execute("select prompt_hash from item where purpose='protected'")}
    if con.execute("select count(*) from item where purpose='protected'").fetchone()[0]!=456: raise ValueError('bank')
    for key,art,p in con.execute("select item.id,artifact,payload from item join audit04 using(id) where artifact in ('thinking04','seeds') and grade='B' order by item.id"):
        d=json.loads(p)
        s=d.get('seed',d)
        bank[art].append(dict(key=key,prompt=s['prompt'],history=s.get('history',[]),answer=d.get('target',d)['example'],criterion=d.get('target',d)['criterion']))
    con.close()
    for line in (folder/'scenarios14.jsonl').read_text().splitlines():
        d=json.loads(line)
        bank[d['group']].append(dict(key=d['id'],prompt=d['prompt'],answer=dump(d['reference']),trace=d.get('trace',[])))
    picks=defaultdict(list)
    with (folder/'evidence.tsv').open() as f:
        for r in csv.DictReader(f,delimiter='\t'):
            picks[r['source']].append(int(r['row']))
    with queue.open() as f:
        for r in csv.DictReader(f,delimiter='\t'):
            if r['source'] in ('belle','coig') or r['stratum']=='zho':
                picks[r['source']].append(int(r['row']))
    ext=json.loads((ROOT/'external.json').read_text())
    for name in ('math','code'):
        path=base/(name+'.parquet')
        verify(path,ext[name][-1])
        selected=set(rng.sample(picks[name],160))
        cols=['problem','solution'] if name=='math' else ['input','output','unit_tests']
        pos=0
        for batch in pq.ParquetFile(path).iter_batches(batch_size=512,columns=cols):
            for row in batch.to_pylist():
                if pos in selected:
                    bank[name].append(dict(key=f'{name}:{pos}',prompt=row[cols[0]],answer=row[cols[1]],tests=row.get('unit_tests')))
                pos+=1
    for entry in json.loads((ROOT/'manifest13.json').read_text()):
        name=entry['name']
        if name not in ('coig','aya','belle'):continue
        path=raw/entry['file']
        verify(path,entry['sha256'])
        selected=set(rng.sample(picks[name],80))
        for idx,r in enumerate(rows(name,path)):
            if idx not in selected: continue
            (q,a),kind=extract(name,r)
            bank[name].append(dict(key=f'{name}:{idx}',prompt=q,answer=a))
    chosen=[]
    seen=set()
    for area,allocation in enumerate([{'math':120},{'code':120},{'stock':30,'retry':30,'pages':30},
                                      {'join':30,'capacity':30},{'aya':50,'coig':50,'belle':50},
                                      {'thinking04':24,'seeds':36}]):
        for source,n in allocation.items():
            pool=bank[source]
            rng.shuffle(pool)
            for row in pool:
                if check([row['prompt'],row['answer'] if row['answer']!='[]' else '空列表'],protected,seen)!='queued':continue
                row.update(area=AREAS[area],source=source,train_allowed=False)
                chosen.append(row)
                n-=1
                if not n:break
            if n:raise ValueError((source,n))
    counts=Counter(x['area'] for x in chosen)
    if sum(TARGETS.values())!=1000000 or any(counts[k]*1000000!=600*v for k,v in TARGETS.items()):raise ValueError('allocation')
    with (folder/'pilot14.jsonl').open('x') as fp:
        for row in chosen:fp.write(dump(row)+'\n')
    for label in ('A','B'):
        rng.shuffle(chosen)
        with (folder/f'form14-{label}.csv').open('x',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f)
            w.writerow(HEADER)
            for r in chosen:w.writerow([r['key'],digest(dump(r)),r['area']]+['']*8)
    print(counts)

if __name__=='__main__':
    os.umask(0o077)
    make(*map(Path,sys.argv[1:]))
