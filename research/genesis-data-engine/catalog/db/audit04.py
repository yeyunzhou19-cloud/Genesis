"""Build a private, review-only snapshot. Never export raw content."""
import json, os, re, sqlite3, sys, tempfile
from collections import Counter, defaultdict
from pathlib import Path
from warehouse import add, digest, dump, norm, report
from general import generate

ROOT=Path(__file__).resolve().parent
CONTACT=re.compile(r'[\w.+-]+@[\w.-]+\.\w+|(?<!\d)1[3-9]\d{9}(?!\d)')


def expand(db):
    for card in json.loads((ROOT/'discovery.json').read_text()):
        if card['train_allowed'] is not False:
            raise ValueError('unsafe source')
        db.execute('INSERT INTO source VALUES(?,?,?)',(card['id'],card['status'],dump(card)))
    raw=(ROOT/'dilemmas.txt').read_text()
    db.execute("INSERT INTO artifact VALUES('thinking04','Genesis','04','dilemmas.txt',?)",(digest(raw),))
    lines=raw.splitlines()
    if len(set(x.split('|')[0] for x in lines))!=12 or len(lines)!=12:
        raise ValueError('coverage')
    for i,line in enumerate(lines,1):
        focus,*fields=line.split('|')
        if len(fields)!=6 or not all(x.strip() for x in fields):
            raise ValueError('invalid pair')
        group=f'thinking04:{i:02}'
        for j in range(2):
            q,a,c=fields[j*3:j*3+3]
            d=dict(prompt=q,example=a,criterion=c,focus=focus,section='s05')
            add(db,group+str(j),'thinking04',group,'candidate',q,d,['unreviewed','rights_pending'])


def clean(s):
    return CONTACT.sub('[REDACTED]',s.replace('\r\n','\n').strip('\r\n'))


def audit(db):
    db.execute('CREATE TABLE audit04(id TEXT PRIMARY KEY REFERENCES item(id), grade TEXT, reasons TEXT, question TEXT, answer TEXT)')
    keys={(d['prompt'],d['example']) for d in generate() if d['verification']=='key_and_computation'}
    index=defaultdict(set)
    reasons=defaultdict(set)
    pending={}
    for key,art,g,role,p,f in db.execute("SELECT id,artifact,group_id,purpose,payload,flags FROM item ORDER BY purpose DESC,id"):
        d=json.loads(p)
        seed=d.get('seed',d)
        q=seed['prompt']
        a=d.get('target',d).get('example',d.get('response',''))
        if role=='candidate':
            r=reasons[key]
            r.update(set(json.loads(f)) & {'near_protected','duplicate','protected_overlap','echo','score_not_one','syntax_review','score_missing'})
            if not q.strip() or not a.strip(): r.add('blank')
            if CONTACT.search(p): r.add('contact')
            if re.search(r'[\x00-\x08\x0b-\x1f\u202a-\u202e]',q.replace('\r','')+a.replace('\r','')): r.add('control')
            grade='C' if art in ('dialog','math','code') else 'B'
            if art=='general01' and (q,a) in keys: grade='A'
            pending[key]=(grade,clean(q),clean(a))
        for pos,s in enumerate([q]+[t['content'] for t in seed.get('history',[])]):
            x=norm(s)
            if not x: continue
            grams=frozenset(x[i:i+5] for i in range(max(1,len(x)-4)))
            if role=='candidate':
                hits=Counter(v for token in grams for v in index[token])
                for (other,group,kind,y,size,prior),n in hits.items():
                    if other==key: continue
                    if kind=='candidate' and (pos or prior): continue
                    if x==y or (group!=g and n>=0.82*(len(grams)+size-n)):
                        if kind=='protected': reasons[key].add('protected_match')
                        else:
                            reasons[key].add('collision')
                            reasons[other].add('collision')
            for token in grams: index[token].add((key,g,role,x,len(grams),pos))
    for k,(grade,q,a) in pending.items():
        db.execute('INSERT INTO audit04 VALUES(?,?,?,?,?)',(k,'Q' if reasons[k] else grade,dump(sorted(reasons[k])),q,a))
    return dict(grades=dict(db.execute('SELECT grade,count(*) FROM audit04 GROUP BY grade')),
                reasons=dict(Counter(x for k in pending for x in reasons[k])),warehouse=report(db))


def build(old,new,extend=expand,finish=None):
    if new.exists(): raise FileExistsError(new)
    with tempfile.TemporaryDirectory(dir=new.parent) as tmp:
        path=Path(tmp)/'private.db'
        src=sqlite3.connect(old.resolve().as_uri()+'?mode=ro',uri=True)
        db=sqlite3.connect(path)
        try:
            src.backup(db)
            db.execute('PRAGMA foreign_keys=ON')
            with db:
                db.execute('BEGIN')
                if db.execute("SELECT count(*) FROM item WHERE purpose='protected'").fetchone()[0]!=456:
                    raise ValueError('protected bank incomplete')
                extend(db)
                result=audit(db)
                if finish is not None: finish(db)
                if result['warehouse']['training'] or db.execute('PRAGMA foreign_key_check').fetchall() or db.execute('PRAGMA integrity_check').fetchone()!=('ok',):
                    raise ValueError('unsafe snapshot')
        finally:
            src.close()
            db.close()
        path.chmod(0o600)
        os.link(path,new)
    return result


if __name__=='__main__':
    print(json.dumps(build(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
