"""Import pinned local train shards into a fresh review-only snapshot."""
import hashlib,json,re,sys
from collections import Counter,defaultdict
from pathlib import Path
from audit04 import ROOT,CONTACT,build
from sample import units
from warehouse import add,digest,dump,norm


def ingest(db,raw,manifest,limit,stats):
    if not 1<=limit<=2000: raise ValueError('limit per source')
    if db.execute("select count(*) from item where artifact='general07' AND purpose='candidate'").fetchone()[0]!=40:
        raise ValueError('requires round 07')
    db.execute("CREATE INDEX IF NOT EXISTS group08 ON item(artifact,group_id)")
    db.execute("CREATE TABLE IF NOT EXISTS sample08(id TEXT PRIMARY KEY REFERENCES item(id),batch TEXT,stratum TEXT)")
    batch=digest(dump(sorted(k for k, in db.execute('SELECT id FROM item')))+dump(manifest)+str(limit))
    for tag,(src,rev,part,sha) in manifest.items():
        status,card=db.execute('SELECT status,card FROM source WHERE id=?',(src,)).fetchone()
        card=json.loads(card)
        if (status!='review' or card['status']!='review' or card['id']!=src or
            card['train_allowed'] is not False or card['revision'] not in (None,rev)):
            raise ValueError('source policy '+tag)
        path=raw/(tag+'.parquet')
        with path.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=sha: raise ValueError('digest '+tag)
        entry=(tag,src,rev,part,sha)
        old=db.execute('SELECT * FROM artifact WHERE id=?',(tag,)).fetchone()
        if old and old!=entry: raise ValueError('revision '+tag)
        if not old: db.execute('INSERT INTO artifact VALUES(?,?,?,?,?)',entry)
        counts=Counter()
        for group,category,indices,q,a,flags in units(tag,path,card):
            if counts['added']>=limit: break
            if flags:
                counts['source_filter']+=1
                continue
            if not all(isinstance(s,str) and s.strip() and len(s)<=16000 for s in (q,a)) or not norm(q):
                counts['invalid']+=1
                continue
            if CONTACT.search(q+' '+a) or re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f]',q+a):
                counts['sensitive_or_control']+=1
                continue
            if norm(q)==norm(a):
                counts['echo']+=1
                continue
            key=tag+':'+str(indices[-1])
            gid=tag+':'+group
            if db.execute('SELECT 1 FROM item WHERE artifact=? AND group_id=?',(tag,gid)).fetchone():
                counts['seen_group']+=1
                continue
            if db.execute('SELECT 1 FROM item WHERE prompt_hash=?',(digest(norm(q)),)).fetchone():
                counts['exact_overlap']+=1
                continue
            add(db,key,tag,gid,'candidate',q,dict(rows=indices,category=category,prompt=q,response=a),
                ['unreviewed','rights_pending'])
            counts['added']+=1
        stats[tag]=dict(counts)
    if not any(c.get('added') for c in stats.values()): raise ValueError('no new candidates')
    db.execute('DROP TABLE audit04')
    return batch


def select_review(db,batch,prior):
    pools=defaultdict(list)
    for k,tag,q in db.execute("""SELECT i.id,i.artifact,a.question FROM item i JOIN audit04 a ON i.id=a.id
        WHERE a.grade='C' AND i.purpose='candidate'"""):
        if k not in prior:
            pools[(tag,int(len(q)>120)+int(len(q)>400))].append(k)
    for (tag,size),keys in sorted(pools.items()):
        keys.sort(key=lambda k:digest(batch+k))
        for k in keys[:max(1,(len(keys)+9)//10)]:
            db.execute('INSERT INTO sample08 VALUES(?,?,?)',(k,batch,f'{tag}-{size}'))


def run(old,new,raw,limit,manifest):
    stats={}
    state={}
    def extend(db):
        state['prior']={k for k, in db.execute('SELECT id FROM item')}
        state['batch']=ingest(db,raw,manifest,limit,stats)
    def finish(db):
        select_review(db,state['batch'],state['prior'])
        stats['sample']=dict(db.execute('SELECT stratum,count(*) FROM sample08 WHERE batch=? GROUP BY stratum',(state['batch'],)))
    return dict(summary=build(old,new,extend,finish),intake=stats)


if __name__=='__main__':
    old,new,raw,limit=sys.argv[1:]
    print(json.dumps(run(Path(old),Path(new),Path(raw),int(limit),json.loads((ROOT/'external.json').read_text())),indent=2))
