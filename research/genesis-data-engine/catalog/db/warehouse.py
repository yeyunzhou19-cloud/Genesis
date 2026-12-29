"""SQLite candidate registry. No training export or executable sample loading."""
import hashlib, json, os, re, sqlite3, sys, unicodedata
from pathlib import Path
from collections import Counter

HERE = Path(__file__).resolve().parent
REV = 'efe91b49efb79b76021dde7768c1c9c6acf6938f'
FILES = ('cases','quick60','full300','diagnostics','cai_examples','seeds','targets')
SCHEMA = """
CREATE TABLE source(id TEXT PRIMARY KEY, status TEXT NOT NULL, card TEXT NOT NULL);
CREATE TABLE artifact(id TEXT PRIMARY KEY,source TEXT REFERENCES source(id),revision TEXT NOT NULL,
 path TEXT NOT NULL, sha256 TEXT NOT NULL, UNIQUE(source,revision,path));
CREATE TABLE item(id TEXT PRIMARY KEY,artifact TEXT NOT NULL REFERENCES artifact(id),
 group_id TEXT NOT NULL, purpose TEXT NOT NULL CHECK(purpose IN ('protected','candidate')),
 prompt_hash TEXT NOT NULL, payload TEXT NOT NULL, flags TEXT NOT NULL);
CREATE INDEX by_hash ON item(prompt_hash);
CREATE INDEX by_group ON item(group_id);
CREATE TABLE review(id INTEGER PRIMARY KEY,item_id TEXT NOT NULL REFERENCES item(id),
 reviewer TEXT NOT NULL CHECK(length(trim(reviewer))>0),
 verdict TEXT NOT NULL CHECK(verdict IN ('reject','revise','recommend')),
 reason TEXT NOT NULL CHECK(length(trim(reason))>0),created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TRIGGER protect BEFORE INSERT ON review WHEN
 (SELECT purpose FROM item WHERE id=NEW.item_id)='protected'
 BEGIN SELECT RAISE(ABORT,'protected'); END;
CREATE VIEW queue AS SELECT id,artifact,group_id,flags FROM item
 WHERE purpose='candidate' AND NOT EXISTS (SELECT 1 FROM review WHERE item_id=item.id);
CREATE VIEW training AS SELECT * FROM item WHERE 0;
"""


def dump(x):
    return json.dumps(x,ensure_ascii=False,sort_keys=True,allow_nan=False)


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def norm(q):
    return re.sub(r'[^\w]+','',unicodedata.normalize('NFKC',q).casefold())


def add(db,key,art,group,role,q,payload,flags=()):
    if not norm(q):
        raise ValueError('empty prompt')
    h = digest(norm(q))
    matches = db.execute('SELECT purpose FROM item WHERE prompt_hash=?',(h,)).fetchall()
    reasons = set(flags)
    if matches:
        reasons.add('protected_overlap' if ('protected',) in matches else 'duplicate')
    db.execute('INSERT INTO item VALUES(?,?,?,?,?,?,?)',
               (key,art,group,role,h,dump(payload),dump(sorted(reasons))))


def init(db,folder):
    db.execute('PRAGMA foreign_keys=ON')
    db.executescript(SCHEMA)
    cards = json.loads((HERE.parent/'sources.json').read_text())
    for r in cards:
        if r['train_allowed'] is not False:
            raise ValueError('unsafe catalog')
        db.execute('INSERT INTO source VALUES(?,?,?)',(r['id'],r['status'],dump(r)))
    db.execute("INSERT INTO source VALUES('Genesis','internal','{}')")
    data = {}
    hashes = json.loads((HERE/'inputs.json').read_text())
    for name in FILES:
        raw = (folder/(name+'.json')).read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        if hashes[name]['sha256']!=sha:
            raise ValueError('input mismatch '+name)
        db.execute('INSERT INTO artifact VALUES(?,?,?,?,?)',
                   (name,'Genesis',REV,hashes[name]['path'],sha))
        rows = json.loads(raw)
        data[name] = rows['questions'] if isinstance(rows,dict) else rows
    for name in FILES[:5]:
        for row in data[name]:
            key = name+':'+str(row['id'])
            add(db,key,name,key,'protected',row['prompt'],row)
    targets = {r['id']:r for r in data['targets']}
    if len(targets)!=len(data['seeds']) or len(targets)!=len(data['targets']):
        raise ValueError('unpaired')
    for r in data['seeds']:
        i = r['id']
        group = i[:3] if i.startswith('w') else i.removesuffix('a').removesuffix('b')
        add(db,'seed:'+i,'seeds','seed:'+group,'candidate',r['prompt'],
            dict(seed=r,target=targets[i],target_artifact='targets'),['unreviewed'])


def report(db):
    return dict(items=dict(db.execute('SELECT artifact,count(*) FROM item GROUP BY artifact')),
                sources=db.execute('SELECT COUNT(*) FROM source').fetchone()[0],
                candidate_groups=db.execute("SELECT COUNT(DISTINCT group_id) FROM item WHERE purpose='candidate'").fetchone()[0],
                review_count=db.execute('SELECT count(*) FROM review').fetchone()[0],
                flags=dict(Counter(f for row in db.execute('SELECT flags FROM item') for f in json.loads(row[0]))),
                training=db.execute('SELECT count(*) FROM training').fetchone()[0])


def build(folder,out,raw=None):
    os.umask(0o077)
    if out.exists():
        raise FileExistsError(out)
    tmp = out.with_suffix(out.suffix+'.building')
    tmp.touch(exist_ok=False)
    db = sqlite3.connect(tmp)
    try:
        with db:
            init(db,folder)
            if raw:
                from sample import sample
                sample(db,raw,add)
        if db.execute('PRAGMA integrity_check').fetchone()!=('ok',) or db.execute('PRAGMA foreign_key_check').fetchall():
            raise ValueError('integrity')
        info = report(db)
    finally:
        db.close()
    os.link(tmp,out)
    tmp.unlink()
    return info


if __name__=='__main__':
    print(dump(build(*map(Path,sys.argv[1:]))))
