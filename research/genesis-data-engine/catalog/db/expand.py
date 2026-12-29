"""Immutable v2 review snapshot, no training export."""
import ast, hashlib, json, os, re, sqlite3, sys
from collections import Counter
from pathlib import Path
from warehouse import norm, add, report, dump
from sample import sample, rows


def grams(text):
    s=norm(text)
    return {s[i:i+5] for i in range(len(s)-4)}


def inspect(db,raw):
    protected=[grams(json.loads(r[0])['prompt']) for r in db.execute("SELECT payload FROM item WHERE purpose='protected'")]
    scores={i:r['average_test_score'] for i,r in rows(raw/'code.parquet',['average_test_score'])}
    stats=Counter()
    for key,tag,payload,flags in db.execute("SELECT id,artifact,payload,flags FROM item WHERE artifact IN ('dialog','math','code')").fetchall():
        d=json.loads(payload)
        q,a=d['prompt'],d['response']
        f=set(json.loads(flags))
        x=grams(q)
        if x and any(len(x&p)>=.8*len(x|p) for p in protected if p and .8*len(p)<=len(x)<=1.25*len(p)):
            f.add('near_protected')
        if norm(a)==norm(q):
            f.add('echo')
        if tag=='code':
            score=scores[d['rows'][0]]
            if score is None or score!=1:
                f.add('score_missing' if score is None else 'score_not_one')
            pieces=re.findall(r'```(?:python|py)\s*\n(.*?)```',a,re.S|re.I)
            if not pieces:
                f.add('no_python_fence')
            else:
                for part in pieces:
                    try:
                        ast.parse(part.strip())
                    except (SyntaxError,ValueError,RecursionError):
                        f.add('syntax_review')
        if tag=='math' and r'\boxed{' not in a:
            f.add('no_box_marker')
        if re.search(r'https?://',q+' '+a):
            f.add('contains_url')
        stats.update(f)
        db.execute('UPDATE item SET flags=? WHERE id=?',(dump(sorted(f)),key))
    return dict(stats)


def main(old,raw,new):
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
        before=report(db)
        sample(db,raw,add,extend=True)
        checks=inspect(db,raw)
        after=report(db)
        if any(after['items'][k]!=before['items'][k]+100 for k in ['code','math','dialog']):
            raise ValueError('incorrect delta')
        if db.execute('PRAGMA integrity_check').fetchone()!=('ok',) or db.execute('PRAGMA foreign_key_check').fetchall():
            raise ValueError('integrity')
    db.close()
    os.link(tmp,new)
    tmp.unlink()
    print(dump(dict(after=after,external_checks=checks)))


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
