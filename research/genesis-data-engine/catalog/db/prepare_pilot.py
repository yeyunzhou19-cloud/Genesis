"""Model-neutral CPU staging, never imports records into production."""
from pilot_tasks import *
import contextlib,os,sys,zipfile,re,unicodedata,tempfile
from pathlib import Path

LOCK={'Registry-R19':'d065434c82ff38e7827414b7ef286bd98ba59c8ece0813f0c6c8895c3c7236e5',
      'ReleasePlan-R22':'62b7eccb4d0180d209070aa79001e4308698bb620828ff011de8fca88cdacf57',
      'Candidates-23':'607f5b8463567996279a4ebaadac7b230ff0f376b5f9968106625ccd4d972b2d'}
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def key(q):
    return hashlib.sha256(re.sub(r'[^\w]+','',unicodedata.normalize('NFKC',q).casefold()).encode()).digest()
def old_hit(reg,h):
    return bool(reg.execute('select 1 from record19 where substr(h,1,8)=? and h=? limit 1',(h[:8],h)).fetchone()
        or reg.execute('select 1 from item where prompt_hash=? limit 1',(h.hex(),)).fetchone())
def stage(c,reg,z):
    locks=json.loads(z.read('inputs.json'))
    stats=json.loads(z.read('stats.json'))
    sample=list(map(int,z.read('sample50.txt').splitlines()))
    counts=collections.Counter()
    c.executescript("""create table tables23(pos integer primary key,id text unique,grp text,source text,
      source_sha text,qhash text,fullhash text,answer_sha text,coordinates text,status text,flags text,
      sample integer,train_allowed integer not null default 0 check(train_allowed=0));
      create index family on tables23(grp);
      create view training as select * from tables23 where train_allowed=1;""")
    seen=set();first=[];hashes=set()
    for i,r in enumerate(map(json.loads,z.open('index.jsonl'))):
        check(i==r['pos'] and r['train_allowed'] is False,'position/approval')
        coords=r['cell_positions']
        check(coords and all(type(x)==int and type(y)==int and x>0 and y>=0 for bucket in coords for x,y in bucket),'coordinates')
        status=('hold' if r['flags'] else 'single_unique' if len(coords)==1 and len(coords[0])==1
                else 'multi_or_repeated' if all(coords) else 'needs_reasoning_check')
        check(status==r['status'],'status')
        for f in ['prompt_hash','question_hash']:
            h=bytes.fromhex(r[f])
            check(len(h)==32 and not old_hit(reg,h),'registry overlap')
            hashes.add(h)
        if status=='single_unique' and r['group'] not in seen:
            seen.add(r['group'])
            if len(first)<50:first.append(i)
        counts[status]+=1
        c.execute('insert into tables23 values(?,?,?,?,?,?,?,?,?,?,?,?,0)',(i,r['id'],r['group'],r['context'],
          locks[r['context'][:-4]+'.tsv'],r['question_hash'],r['prompt_hash'],r['answer_sha'],encode(coords),
          status,encode(r['flags']),int(i in sample)))
    check(counts==stats['status'] and i+1==11321 and first==sample and len(seen)==1147,'handoff')
    check(c.execute('pragma integrity_check').fetchall()==[('ok',)] and not c.execute('select 1 from training').fetchone(),'staging')
    c.commit()
    return counts,hashes

def build(root,dest):
    check(not dest.exists(),'new destination required')
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp,contextlib.ExitStack() as stack:
        t=Path(temp);out=t/'snapshot';out.mkdir(mode=0o700)
        def load(name):
            p=root/('Genesis-'+name+'.zip')
            check(sha(p)==LOCK[name],name+' source changed')
            return stack.enter_context(zipfile.ZipFile(p))
        def read(z,file):
            p=Path(z.extract(file,t))
            c=stack.enter_context(contextlib.closing(sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True)))
            c.execute('pragma trusted_schema=off')
            c.execute('pragma mmap_size=268435456')
            check(not c.execute('select 1 from training limit 1').fetchone(),'training state changed')
            return c
        reg=read(load('Registry-R19'),'genesis19.sqlite')
        plan=read(load('ReleasePlan-R22'),'plan.sqlite')
        check(reg.execute('select count(*) from record19').fetchone()==plan.execute('select count(*) from grades').fetchone()==(1561049,),'inventory')
        with contextlib.closing(sqlite3.connect(out/'tables23.sqlite')) as db:
            counts,hashes=stage(db,reg,load('Candidates-23'))
        report=dict(inputs=LOCK,r23=counts,registry_addresses=1561049,released=0,model=None,template=None)
        for split in ['candidate','eval']:
            data=[x for x in generate() if x['split']==split]
            data.sort(key=lambda x:x['id'])
            for x in data:
                h=key(x['messages'][0]['content'])
                check(h not in hashes and not old_hit(reg,h),'exact overlap')
                hashes.add(h)
            report[split]=dict(rows=len(data),families=len({r['family'] for r in data}),
                    over_12000_chars=sum(len(r['messages'][0]['content'])>12000 for r in data))
            if split=='candidate':
                (out/'candidates.jsonl').write_text(''.join(encode(x)+'\n' for x in data))
            else:
                (out/'eval_inputs.jsonl').write_text(''.join(encode(dict(id=x['id'],prompt=x['messages'][0]['content']))+'\n' for x in data))
                (out/'eval_key.jsonl').write_text(''.join(encode(dict(id=x['id'],answer=x['messages'][1]['content'],area=x['area']))+'\n' for x in data))
        (out/'report.json').write_text(json.dumps(report,indent=2))
        out.rename(dest)
        return report

if __name__=='__main__':
    os.umask(0o077)
    print(build(*map(Path,sys.argv[1:])))
