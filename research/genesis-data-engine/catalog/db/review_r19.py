"""Independent batch review. The registry stays immutable."""
import argparse,csv,hashlib,io,json,os,sqlite3,tempfile,unicodedata,zipfile
from pathlib import Path
from registry19 import connect,require,dump,checksum

def verify(c):
    require(c.execute('PRAGMA integrity_check').fetchall()==[('ok',)] and not c.execute('PRAGMA foreign_key_check').fetchone(),'integrity')
    def n(sql):return c.execute(sql).fetchone()[0]
    size={t:n('select count(*) from '+t) for t in ['shard','origin','related','scenario','sample','training']}
    require(size==dict(shard=6,origin=63341,related=2639,scenario=16,sample=157,training=0),'inventory')
    size.update(pairs=n('select count(*) from origin where answers=2'),families=n('select count(distinct family) from origin'),
      old_questions=n('select count(distinct h) from related'),different=n('select count(*) from needs_comparison'),
      status=dict(c.execute('select progress,count(*) from summary group by progress')))
    size['anchor']=dict(c.execute("select anchor,count(*) from related group by anchor"))
    require(size['anchor']=={'registered':2196,'raw_only':443},'anchors')
    require(not n("select count(*) from (select family from scenario group by family having count(*)<>2)"),'CAI pair')
    require(not n("select count(*) from origin where state is not case when src='mb' then 'hold' else 'pending' end"),'policy')
    require(not n("select count(*) from sample s join origin o using(src,pos) where s.id<>lower(hex(o.h)) or s.answers<>o.answers"),'sample binding')
    require((size['pairs'],size['families'],size['old_questions'],size['different'])==(8136,48049,2583,75),'counts')
    require(not n('select count(*) from opinion o left join assignment a using(slot,reviewer) where a.slot is null'),'reviewer')
    return size

HEADER=['ID','答案数','信息是否充分','事实和执行证据','权限与隐私','来源权利依据','判断（单答可用或退修，双答另可选1或2或均可或均不可）','理由']
def import_sheet(c,slot,who,payload):
    who=unicodedata.normalize('NFKC',who).strip().casefold()
    require(slot in ('A','B') and 1<=len(who)<=96,'identity')
    require(len(payload)<=8_000_000,'sheet too large')
    receipt=hashlib.sha256(payload).hexdigest()
    reader=csv.reader(io.StringIO(payload.decode('utf-8-sig'),newline=''),strict=True)
    require(next(reader,None)==HEADER,'header')
    assigned=c.execute('select reviewer from assignment where slot=?',(slot,)).fetchone()
    if assigned:require(assigned==(who,),'different reviewer')
    else:c.execute('insert into assignment values(?,?)',(slot,who))
    valid=dict(c.execute('select id,answers from sample'))
    n=0
    for row in reader:
        require(len(row)==8,'number of fields')
        key,num,*fields=[v.strip() for v in row]
        require(key in valid and str(valid.pop(key))==num,'unknown, duplicate or wrong count')
        if not any(fields):continue
        require(all(0<len(v)<=4000 for v in fields),'incomplete assessment')
        decision,reason=fields[-2:]
        allowed={'退修','证据不足'}|({'可用'} if num=='1' else {'1','2','均可','均不可'})
        require(decision in allowed,'invalid decision')
        checks=dump(fields[:-2])
        previous=c.execute('select decision,reason,checks from opinion where slot=? and id=?',(slot,key)).fetchone()
        if previous:
            require(previous==(decision,reason,checks),'previous opinion cannot be overwritten')
            continue
        c.execute('insert into opinion(id,slot,reviewer,decision,reason,checks,receipt) values(?,?,?,?,?,?,?)',
                  (key,slot,who,decision,reason,checks,receipt))
        n+=1
    require(n>0,'no new reviews')
    return n

def submit(db,slot,who,sheet,out):
    require(not out.exists() and not db.is_symlink(),'new file required')
    require(sheet.stat().st_size<=8_000_000,'sheet too large')
    with tempfile.TemporaryDirectory(dir=out.parent) as folder:
        tmp=Path(folder)/'next'
        src=connect(db)
        c=sqlite3.connect(tmp)
        try:
            src.backup(c)
            c.execute('PRAGMA foreign_keys=ON')
            c.execute('PRAGMA trusted_schema=OFF')
            c.execute('BEGIN IMMEDIATE')
            added=import_sheet(c,slot,who,sheet.read_bytes())
            result=verify(c)
            c.commit()
        finally:
            c.close()
            src.close()
        tmp.chmod(0o600)
        os.link(tmp,out)
    return dict(added=added,review=result)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('db',type=Path)
    cmd=p.add_subparsers(dest='cmd',required=True)
    for key in ['verify','differences','disagreements']:cmd.add_parser(key)
    a=cmd.add_parser('case')
    a.add_argument('review_zip',type=Path);a.add_argument('number',type=int)
    a=cmd.add_parser('origin')
    a.add_argument('src');a.add_argument('pos',type=int)
    a=cmd.add_parser('submit')
    a.add_argument('slot',choices=['A','B']);a.add_argument('reviewer')
    a.add_argument('sheet',type=Path);a.add_argument('out',type=Path)
    a=p.parse_args()
    if a.cmd=='submit':return submit(a.db,a.slot,a.reviewer,a.sheet,a.out)
    c=connect(a.db)
    try:
        if a.cmd=='verify':return verify(c)
        c.row_factory=sqlite3.Row
        if a.cmd=='case':
            item=c.execute("select id,sha from sample where ordinal=?",(a.number,)).fetchone()
            require(item is not None,'sample index 0..156')
            sha=c.execute("select sha from provenance where name='Genesis-Review-19.zip'").fetchone()[0]
            require(checksum(a.review_zip)==sha,'wrong review archive')
            with zipfile.ZipFile(a.review_zip) as z,z.open('review/cases.jsonl') as f:
                obj=next(json.loads(line) for i,line in enumerate(f) if i==a.number)
            require(obj['id']==item[0] and hashlib.sha256(dump(obj).encode()).hexdigest()==item[1],'case changed')
            return obj
        if a.cmd=='origin':
            row=c.execute("""select alias,pos,member,raw_line,other,answers,state,version,sha,license_label,
                          signal,0 as train_allowed from origin join shard using(src) where src=? and pos=?""",(a.src,a.pos)).fetchone()
            require(row is not None,'missing row')
            return dict(row,license_label=json.loads(row['license_label']))
        if a.cmd=='differences':
            return [dict(x) for x in c.execute('select * from needs_comparison order by old_pos,raw_line')]
        return [dict(x) for x in c.execute("select * from summary where progress='disagree' order by src,pos")]
    finally:c.close()
if __name__=='__main__':
    os.umask(0o077)
    print(json.dumps(main(),ensure_ascii=False,indent=2))
