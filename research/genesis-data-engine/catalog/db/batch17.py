"""Bulk review for the pinned coding shard only. Private outputs, no training."""
import ast,csv,json,os,hashlib,re,sys,tempfile,time
from pathlib import Path
from collections import Counter
from wasi16 import PILOT,Runner
INDEX='c05cd51ae847e9c855d0be7a67cded6ee4d3e783637eaadea34d5dd239f97800'
CODE='342757e0c6b706c8f68cf0a867ead5c417d0273726453dbcfc934f5c3c6ca891'
def verify(p,h):
    with p.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=h:raise ValueError(p.name)

def analyze(source,tests):
    if len(source)>16000 or len(tests)>50 or sum(map(len,tests))>32000:return 'size',None
    try:
        tree=ast.parse(source)
        cases=[ast.parse(t) for t in tests]
    except (SyntaxError,RecursionError,ValueError):return 'parse',None
    fp=hashlib.sha256(ast.dump(tree).encode()).hexdigest()
    if not cases or not all(any(isinstance(n,ast.Assert) for n in ast.walk(c)) for c in cases):
        return 'missing_assert',fp
    if len({ast.dump(c) for c in cases})<3:return 'few_tests',fp
    names={n.name for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
    if not all(any(isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in names
                   for n in ast.walk(c)) for c in cases):return 'indirect',fp
    for unit in [tree]+cases:
        for n in ast.walk(unit):
            if isinstance(n,(ast.Import,ast.ImportFrom,ast.Global,ast.Nonlocal)):return 'outside_scope',fp
            if isinstance(n,ast.Name) and n.id in {'open','eval','exec','compile','globals','vars','locals','input','getattr','setattr','__import__','breakpoint','help','exit','quit'}:return 'outside_scope',fp
            if isinstance(n,ast.Attribute) and n.attr.startswith('__'):return 'outside_scope',fp
    return 'eligible',fp

def scan(parquet,index,pilot,folder):
    import pyarrow.parquet as pq
    verify(parquet,CODE);verify(index,INDEX);verify(pilot,PILOT)
    with index.open() as f:
        ids={int(r['row']) for r in csv.DictReader(f,delimiter='\t') if r['source']=='code'}
    prior={int(d['key'].split(':')[1]) for d in map(json.loads,pilot.read_text().splitlines()) if d['source']=='code'}
    if len(ids)!=32287 or len(prior)!=120 or not prior<=ids:raise ValueError('scope')
    seen=set()
    n=0
    result=[]
    tasks=[]
    for batch in pq.ParquetFile(parquet).iter_batches(batch_size=256,columns=['input','output','unit_tests']):
        for r in batch.to_pylist():
            i=n;n+=1
            if i not in ids:continue
            blocks=re.findall(r'```python[ \t]*\n([\s\S]*?)```',r['output'])
            tests=json.loads(r['unit_tests'])
            tag,h=analyze('\n'.join(blocks),tests)
            dup=bool(h and h in seen)
            if h:seen.add(h)
            if tag=='eligible' and len(blocks)!=1:tag='multiple_blocks'
            if tag=='eligible' and re.search(r'password|crypto|malware|exploit|vulnerabilit|credential|ransom|betting|casino|gambl|alcohol|weapon|cipher|encrypt|decrypt|hacking|phishing|poker|blackjack|lottery|keylogger|brute.force',r['input'],re.I):tag='outside_scope'
            result.append((i,tag,dup,i in prior))
            if tag=='eligible' and not dup and i not in prior:
                tasks.append((i,blocks[0],tests))
    if len(result)!=len(ids):raise ValueError('missing rows')
    with (folder/'structural.csv').open('x',newline='') as f:
        w=csv.writer(f);w.writerow(['row','static','same_ast','prior']);w.writerows(result)
    tasks.sort(key=lambda x:hashlib.sha256(('Genesis17/'+str(x[0])).encode()).digest())
    print(Counter(r[1] for r in result),len(tasks),flush=True)
    return tasks

def run(folder,archive,tasks,limit):
    with tempfile.TemporaryDirectory() as tmp:
        runner=Runner(archive,Path(tmp))
        runner.selftest()
        print('controls passed',flush=True)
        started=time.monotonic()
        with (folder/'runs.tsv').open('x',buffering=1) as f:
            f.write('row\tflags\telapsed_ms\n')
            for i,src,tests in tasks[:limit]:
                # New guest per question, fresh namespace per test within the same guest.
                before=time.monotonic()
                flags=runner.case(src,tests)
                f.write(f'{i}\t{flags}\t{round((time.monotonic()-before)*1000)}\n')
        print(time.monotonic()-started)

if __name__=='__main__':
    os.umask(0o077)
    parquet,index,pilot,archive,folder=map(Path,sys.argv[1:6])
    jobs=scan(parquet,index,pilot,folder)
    run(folder,archive,jobs,int(sys.argv[6]))
