"""Review-only deterministic samples. Never evaluate or execute dataset strings."""
from pathlib import Path
import hashlib, json, random, re, sys
from collections import defaultdict
from itertools import zip_longest
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import screen


def rows(path,cols):
    pos = 0
    for batch in pq.ParquetFile(path).iter_batches(batch_size=512,columns=cols):
        for row in batch.to_pylist():
            yield pos,row
            pos += 1


def units(tag,path,card):
    if tag=='dialog':
        roots = {}
        cols = 'message_id parent_id message_tree_id role text lang rank deleted review_result'.split()
        for i,r in rows(path,cols):
            if r['parent_id'] is None and r['role']=='prompter' and screen.inspect(card,r)=='pending_review':
                roots[r['message_id']] = (i,r)
        for i,r in rows(path,cols):
            if r['parent_id'] not in roots or r['role']!='assistant' or r['rank']!=0:
                continue
            j,p = roots[r['parent_id']]
            if screen.inspect(card,r)!='pending_review' or p['message_tree_id']!=r['message_tree_id'] or p['lang']!=r['lang']:
                continue
            yield p['message_tree_id'],p['lang'],[j,i],p['text'],r['text'],[]
    else:
        fields = ['problem','solution'] if tag=='math' else ['input','output','domain','average_test_score']
        for i,r in rows(path,fields):
            q,a = (r[k] for k in fields[:2])
            if not (isinstance(q,str) and isinstance(a,str) and q.strip() and a.strip()):
                continue
            status = screen.inspect(card,r)
            group = hashlib.sha256(' '.join(q.casefold().split()).encode()).hexdigest()
            yield group,str(r.get('domain','math')),[i],q,a,([] if status=='pending_review' else [status])


def sample(db,raw,add,extend=False):
    for tag,entry in json.loads((HERE/'external.json').read_text()).items():
        src,rev,part,sha = entry
        status,card = db.execute('SELECT status,card FROM source WHERE id=?',(src,)).fetchone()
        if status!='review':
            raise ValueError(src)
        file = raw/(tag+'.parquet')
        with file.open('rb') as fp:
            if hashlib.file_digest(fp,'sha256').hexdigest()!=sha:
                raise ValueError('hash mismatch '+tag)
        if extend:
            previous = db.execute('SELECT * FROM artifact WHERE id=?',(tag,)).fetchone()
            if previous!=(tag,*entry):
                raise ValueError('artifact mismatch')
        else:
            db.execute('INSERT INTO artifact VALUES(?,?,?,?,?)',(tag,*entry))
        buckets = defaultdict(list)
        seen = {g[len(tag)+1:] for g, in db.execute('SELECT group_id FROM item WHERE artifact=?',(tag,))}
        card = json.loads(card)
        for group,category,indices,q,a,flags in units(tag,file,card):
            if group in seen or not re.search(r'\w',q):
                continue
            seen.add(group)
            bucket = category+':'+str(int(len(q)>120)+int(len(q)>400))
            buckets[bucket].append((group,indices))
        rng = random.Random(59 if extend else 43)
        for v in buckets.values():
            rng.shuffle(v)
        ordered = [v for _,v in sorted(buckets.items())]
        selected = {}
        for batch in zip_longest(*ordered):
            for item in batch:
                if item is not None and len(selected)<100:
                    selected[item[0]]=item[1]
            if len(selected)==100:
                break
        if len(selected)!=100:
            raise ValueError('too few '+tag)
        for group,category,indices,q,a,flags in units(tag,file,card):
            if selected.get(group)!=indices:
                continue
            del selected[group]
            flags.extend(['unreviewed','rights_pending'])
            if re.search(r'[\w.+-]+@[\w.-]+\.\w+|(?<!\d)1[3-9]\d{9}(?!\d)',q+' '+a):
                flags.append('possible_contact')
            add(db,tag+':'+str(indices[-1]),tag,tag+':'+group,'candidate',q,
                dict(rows=indices,category=category,prompt=q,response=a),flags)
        if selected:
            raise ValueError('missing rows')
