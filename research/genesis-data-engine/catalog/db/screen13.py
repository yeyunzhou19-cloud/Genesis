"""Private review index only. Row numbers are zero-based."""
import hashlib,json,re,sys,sqlite3,os
from collections import Counter,defaultdict
from pathlib import Path
import pyarrow.parquet as pq
from warehouse import norm,digest

def rows(name,path):
    if path.suffix=='.jsonl':
        with path.open(encoding='utf-8-sig') as f:
            for line in f:
                try: yield json.loads(line)
                except ValueError: yield {}
        return
    cols={'aya':['language_code','inputs','targets'],'chat':['messages'],
          'thinking':['reasoning_language','user','final']}[name]
    for b in pq.ParquetFile(path).iter_batches(batch_size=256,columns=cols):
        yield from b.to_pylist()

def extract(name,r):
    if not isinstance(r,dict): return None
    if name=='chat':
        m=r.get('messages')
        if not m or len(m)<2 or any(not isinstance(x,dict) or x.get('role')!=('user','assistant')[j%2] for j,x in enumerate(m)): return None
        return [x.get('content') for x in m],('open_multi' if len(m)%2 else ('multi' if len(m)>=4 else 'single'))
    if name=='aya': return [r.get('inputs'),r.get('targets')],('zho' if r.get('language_code')=='zho' else 'other')
    if name=='thinking': return [r.get('user'),r.get('final')],str(r.get('reasoning_language'))
    ins=r.get('instruction')
    ctx=r.get('input') or ''
    if not isinstance(ins,str) or not isinstance(ctx,str): return None
    return [ins+'\n'+ctx,r.get('output')],('with_input' if ctx.strip() else 'direct')

BAD=re.compile(r'@[\w.-]+\.\w+|(?<!\d)1[3-9]\d{9}(?!\d)|[\x00-\x08\x0b\x0c\x0e-\x1f\u202a-\u202e]')
def check(parts,protected,seen):
    if not parts or any(not isinstance(x,str) or not x.strip() for x in parts):return 'invalid'
    if sum(map(len,parts))>32000:return 'over_limit'
    if any(BAD.search(x) for x in parts): return 'risk'
    normalized=[norm(x) for x in parts]
    if any(not x for x in normalized):return 'empty_normalized'
    if any(a==b for a,b in zip(normalized[::2],normalized[1::2])):return 'echo'
    hashes=[digest(x) for x in normalized[::2]]
    if protected.intersection(hashes):return 'protected'
    if hashes[0] in seen:return 'repeat_start'
    seen.add(hashes[0])
    return 'queued'

def run(db,raw,output,manifest):
    con=sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)
    protected={h for h, in con.execute("select prompt_hash from item where purpose='protected'")}
    seen={h for h, in con.execute("select prompt_hash from item where purpose='candidate'")}
    if con.execute("select count(*) from item where purpose='protected'").fetchone()[0]!=456 or len(seen)<3000:raise ValueError('baseline')
    con.close()
    summary={}
    output.mkdir(mode=0o700)
    with (output/'queue.tsv').open('x') as f:
        f.write('source\trow\tstratum\n')
        for entry in manifest:
            name=entry['name']
            path=raw/entry['file']
            with path.open('rb') as fp:
                if hashlib.file_digest(fp,'sha256').hexdigest()!=entry['sha256']:raise ValueError(name)
            stats=Counter()
            groups=Counter()
            for i,row in enumerate(rows(name,path)):
                pair=extract(name,row)
                reason=check(pair[0] if pair else None,protected,seen)
                stats[reason]+=1
                if reason=='queued':
                    groups[pair[1]]+=1
                    f.write(f'{name}\t{i}\t{pair[1]}\n')
            summary[name]=dict(total=sum(stats.values()),screen=dict(stats),queued_by_type=dict(groups))
    (output/'summary13.json').write_text(json.dumps(summary,indent=2))
    return summary

if __name__=='__main__':
    os.umask(0o077)
    run(*map(Path,sys.argv[1:4]),json.loads(Path(__file__).with_name('manifest13.json').read_text()))
