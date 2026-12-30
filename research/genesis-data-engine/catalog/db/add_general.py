"""Non-destructive, candidate-only expansion with normalized similarity checks."""
import os,sys,json,sqlite3,hashlib
from pathlib import Path
from collections import Counter
from difflib import SequenceMatcher
from general import generate
from warehouse import norm,add,dump,report


def near(a,b):
    if not a or not b or 2*min(len(a),len(b))<.90*(len(a)+len(b)):
        return False
    m=SequenceMatcher(None,a,b,autojunk=False)
    return m.quick_ratio()>=.90 and m.ratio()>=.90


def insert(db):
    bank=[]
    for key,payload in db.execute('SELECT id,payload FROM item'):
        d=json.loads(payload)
        d=d.get('seed',d)
        bank.append((key,norm(d['prompt'])))
        bank.extend((key,norm(t['content'])) for t in d.get('history',[]))
    batch=generate()
    sha=hashlib.sha256(dump(batch).encode()).hexdigest()
    db.execute("INSERT INTO artifact VALUES('general01','Genesis',?,'general.py+writing.txt',?)",('v1',sha))
    added=[]
    for i,d in enumerate(batch,1):
        key='general01:%03d'%i
        q=norm(d['prompt'])
        if any(near(q,other) for _,other in bank):
            raise ValueError('overlap '+key)
        if any(q==old or (near(q,old) and group!=d['group']) for old,group in added):
            raise ValueError('duplicate '+key)
        added.append((q,d['group']))
        add(db,key,'general01','general01:'+d['group'],'candidate',d['prompt'],d,['unreviewed','rights_pending'])
    return dict(sha=sha,skills=Counter(d['skill'] for d in batch),
                verification=Counter(d['verification'] for d in batch),report=report(db))


def main(old,new):
    os.umask(0o077)
    if new.exists():
        raise FileExistsError(new)
    tmp=new.with_suffix('.building')
    tmp.touch(exist_ok=False)
    src=sqlite3.connect(old.resolve().as_uri()+'?mode=ro',uri=True)
    db=sqlite3.connect(tmp)
    src.backup(db)
    src.close()
    db.execute('PRAGMA foreign_keys=ON')
    with db:
        result=insert(db)
        if result['report']['training'] or db.execute('PRAGMA integrity_check').fetchone()!=('ok',) or db.execute('PRAGMA foreign_key_check').fetchall():
            raise ValueError('integrity')
    db.close()
    os.link(tmp,new)
    tmp.unlink()
    print(dump(result))


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
