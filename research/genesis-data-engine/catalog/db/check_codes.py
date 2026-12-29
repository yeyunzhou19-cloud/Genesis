"""Check reported unit-test metadata only, never run downloaded code."""
import json,sqlite3,sys,hashlib
from pathlib import Path
from collections import Counter
from sample import rows


def check(database,path):
    db=sqlite3.connect(database.resolve().as_uri()+'?mode=ro',uri=True)
    sha=db.execute("SELECT sha256 FROM artifact WHERE id='code'").fetchone()[0]
    with path.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=sha:
            raise ValueError('different shard')
    wanted={json.loads(p)['rows'][0] for p, in db.execute("SELECT payload FROM item WHERE artifact='code'")}
    checks=Counter()
    for i,r in rows(path,['tests_execution_status','average_test_score']):
        if i not in wanted:
            continue
        wanted.remove(i)
        try:
            xs=json.loads(r['tests_execution_status'])
        except (ValueError,TypeError):
            xs=None
        if not isinstance(xs,list) or not xs or any(x not in ('pass','fail') for x in xs):
            checks['unusable']+=1
            continue
        n=xs.count('pass')
        checks['all_pass' if n==len(xs) else 'partial' if n else 'all_fail']+=1
        checks['tests']+=len(xs)
        checks['passed']+=n
        v=r['average_test_score']
        if type(v) not in (int,float) or abs(n/len(xs)-v)>1e-6:
            checks['mismatch']+=1
    if wanted:
        raise ValueError('missing rows')
    return checks


if __name__=='__main__':
    print(json.dumps(check(*map(Path,sys.argv[1:])),sort_keys=True))
