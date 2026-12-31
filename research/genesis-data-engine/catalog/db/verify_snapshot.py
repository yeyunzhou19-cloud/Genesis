"""Offline checks for the shipped private evidence and index. No changes to either database."""
from pathlib import Path
from lookup_index import Index,reader,check,sha
from evidence_store import BASE,check_plan,verify
import hashlib,tempfile,contextlib,json,argparse

def run(db_path,root,registry=None):
    report={}
    with contextlib.closing(reader(db_path)) as c,Index(root,True) as idx:
        report['evidence']=verify(c)
        check(idx.count==1561049,'cache size')
        report['addresses']=idx.count
        report['sources']=len(idx.sources)
        if registry:
            check(sha(registry)==BASE,'expected R19')
            n=0
            for segment in idx.dbs:
                segment.execute('attach database ? as original',(registry.resolve().as_uri()+'?mode=ro',))
                segment.execute('pragma original.mmap_size=268435456')
                n+=segment.execute("""select count(*) from loc l join sources s on s.f=l.f
                   join original.file19 a on a.alias=s.alias and a.sha=s.sha
                   join original.record19 r on r.f=a.f and r.pos=l.pos and r.h=l.h""").fetchone()[0]
            check(n==idx.count,'address mismatch')
            report['exact_matches']=n
        with tempfile.TemporaryDirectory() as tmp:
            plan=Path(tmp)/'test.csv'
            with plan.open('w') as f:
                print('dataset,pos,bucket',file=f)
                for source,query in [('zh','select pos,group_hint from zh'),
                      ('probe','select pos,group_hint from zh join probe using(pos)'),
                      ('pair','select origin,grp from pair')]:
                    for i,g in c.execute(query):
                        print(source,i,'ABC'[g[0]%3],sep=',',file=f)
            report['partition_dry_run']=check_plan(c,plan)
            blocked=0
            for a,b,query in [
                ('zh','zh','select min(pos),max(pos) from zh group by group_hint having count(*)>1 limit 1'),
                ('zh','probe','select z.pos,p.pos from zh z join zh p using(group_hint) join probe d on d.pos=p.pos where z.pos<>p.pos limit 1'),
                ('pair','pair','select min(origin),max(origin) from pair group by grp having count(*)>1 limit 1')]:
                i,j=c.execute(query).fetchone()
                plan.write_text(f'dataset,pos,bucket\n{a},{i},A\n{b},{j},B\n')
                try:check_plan(c,plan)
                except ValueError as error:
                    if str(error)!='group crosses partitions':raise
                    blocked+=1
            check(blocked==3,'split test')
            report['blocked_split_fixtures']=blocked
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('database',type=Path)
    p.add_argument('index',type=Path)
    p.add_argument('--registry',type=Path)
    args=p.parse_args()
    print(json.dumps(run(args.database,args.index,args.registry),indent=2))
