from pathlib import Path
from collections import Counter
import sys,csv,json,statistics,hashlib
from tools17 import parse,BAD,norm,dump,digest

def count(raw,folder):
    def read(name,sep=','):
        with (folder/name).open() as f:return list(csv.DictReader(f,delimiter=sep))
    ids=read('structural.csv')
    runs=read('runs.tsv','\t')
    allowed=[x['row'] for x in ids if x['static']=='eligible' and x['same_ast']==x['prior']=='False']
    allowed.sort(key=lambda x:digest('Genesis17/'+x))
    if len(ids)!=32287 or len(runs)!=1000 or [x['row'] for x in runs]!=allowed[:1000]:raise ValueError('coverage')
    tools=read('tools.csv')
    seen=set()
    held=[]
    candidates={}
    for src in json.loads(Path(__file__).with_name('manifest17.json').read_text()):
        name=src['name']
        data=(raw/name).read_bytes()
        if hashlib.sha256(data).hexdigest()!=src['sha256']:raise ValueError('source')
        chosen={int(x['row']) for x in tools if x['file']==name}
        for i,row in enumerate(json.loads(data)):
            try:q,_,calls=parse(row)
            except (ValueError,KeyError,IndexError,TypeError,StopIteration,AttributeError):continue
            h=digest(norm(q))
            if i in chosen:seen.add(h)
            if not calls and norm(q) and not BAD.search(dump(row)):candidates.setdefault(h,(name,i))
    with (folder/'no_calls.csv').open('x') as f:
        w=csv.writer(f);w.writerow(['file','row'])
        for h,v in candidates.items():
            if h not in seen:held.append(v);w.writerow(v)
    return dict(static=Counter(x['static'] for x in ids),eligible_new=len(allowed),runs=len(runs),
        all_p=sum(set(x['flags'])=={'P'} for x in runs),flags=Counter(''.join(x['flags'] for x in runs)),
        sample_seconds=sum(int(x['elapsed_ms']) for x in runs)/1000,
        distinct_call_name_sequences=len({x['signature_hash'] for x in tools}),call_rows=len(tools),
        no_calls_distinct_unmatched=len(held),training_approved=0)
if __name__=='__main__':print(json.dumps(count(*map(Path,sys.argv[1:])),indent=2))
