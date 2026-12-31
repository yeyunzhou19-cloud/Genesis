"""Isolated synthetic stress test, no source data read or written."""
import hashlib,json,random,tempfile,time,statistics,sys
from pathlib import Path
from lookup_index import append,Index,check

def key(i):return hashlib.sha256(b'fixture-only:'+i.to_bytes(8,'big')).digest()
def run():
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        t=time.perf_counter()
        for batch in range(10):
            append(root,[(1,'demo'+str(batch),key(batch).hex(),1000000)],
                   ((1,j,key(batch*1000000+j)) for j in range(1000000)))
            print(batch+1,flush=True,file=sys.stderr)
        t1=time.perf_counter()
        with Index(root,True) as idx:
            t2=time.perf_counter()
            check(idx.count==10000000,'count')
            rng=random.Random(21)
            times=[]
            for i in rng.sample(range(10000000),1000):
                start=time.perf_counter_ns()
                got=idx.find(key(i))
                times.append((time.perf_counter_ns()-start)/1e6)
                check(got==[('demo'+str(i//1000000),i%1000000)],'retrieval')
            for i in range(10000000,10001000):check(not idx.find(key(i)),'false positive')
            return dict(synthetic_only=True,rows=idx.count,segments=len(idx.entries),
                segment_bytes=sum(e['bytes'] for e in idx.entries),build_seconds=round(t1-t,3),
                reopen_verify_seconds=round(t2-t1,3),hits=1000,misses=1000,
                warm_hit_median_ms=round(statistics.median(times),4),warm_hit_p95_ms=round(sorted(times)[949],4))
if __name__=='__main__':print(json.dumps(run(),indent=2))
