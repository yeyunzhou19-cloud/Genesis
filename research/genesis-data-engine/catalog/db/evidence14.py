"""Create a private review index, never execute upstream code or export training text."""
import hashlib,json,sys,os,re,sqlite3,csv
from collections import Counter,defaultdict
from pathlib import Path
from fractions import Fraction
import pyarrow.parquet as pq
from screen13 import check
from warehouse import norm,digest

ROOT=Path(__file__).resolve().parent
NUM=r'[+-]?\d{1,24}(?:\.\d{1,15}|/\d{1,24})?'

def math_check(solution):
    if solution.count(r'\boxed{')!=1: return 'no_unique_box'
    text=solution.split(r'\boxed{')[1]
    box=re.match(r'\s*('+NUM+r')\s*\}',text)
    frac=re.match(r'\s*([+-]?)\\(?:d|t)?frac\{(-?\d{1,24})\}\{(\d{1,24})\}\s*\}',text)
    outputs=re.findall(r'```output\s*\n([^`]+)```',solution)
    if not (box or frac) or not outputs or not re.fullmatch(NUM,outputs[-1].strip()):
        return 'not_comparable'
    try:
        final=Fraction(box[1]) if box else Fraction(int(frac[2]),int(frac[3]))*(-1 if frac[1]=='-' else 1)
        same=final==Fraction(outputs[-1].strip())
    except (ValueError,ZeroDivisionError):
        return 'invalid_number'
    return 'numeric_agreement' if same else 'numeric_difference'

def code_check(r):
    if r.get('average_test_score')!=1: return 'score_not_one'
    try:
        tests=json.loads(r['unit_tests'])
        votes=json.loads(r['tests_execution_status'])
    except (ValueError,TypeError): return 'missing_test_data'
    if not isinstance(tests,list) or not isinstance(votes,list) or len(tests)!=len(votes) or len(tests)<3 or not all(v=='pass' for v in votes):
        return 'status_mismatch'
    if not all(isinstance(t,str) and t.strip() for t in tests) or len({t.strip() for t in tests})<3:
        return 'few_distinct_tests'
    if not re.search(r'```python\s*\n[\s\S]+?```',r['output']): return 'no_python_block'
    return 'reported_pass'

def run(db,raw,out):
    con=sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)
    protected={k for k, in con.execute("select prompt_hash from item where purpose='protected'")}
    existing={k for k, in con.execute("select prompt_hash from item where purpose='candidate'")}
    if con.execute("select count(*) from item where purpose='protected'").fetchone()[0]!=456 or len(existing)<3000:
        raise ValueError('invalid baseline')
    seen=set(existing)
    out.mkdir(mode=0o700)
    report={}
    manifest=json.loads((ROOT/'external.json').read_text())
    with (out/'evidence.tsv').open('x') as f:
        f.write('source\trow\tcheck\n')
        for tag in ('math','code'):
            path=raw/(tag+'.parquet')
            with path.open('rb') as h:
                if hashlib.file_digest(h,'sha256').hexdigest()!=manifest[tag][-1]: raise ValueError(tag)
            cols=['problem','solution'] if tag=='math' else ['input','output','unit_tests','tests_execution_status','average_test_score']
            totals=Counter()
            i=0
            for batch in pq.ParquetFile(path).iter_batches(batch_size=256,columns=cols):
                for r in batch.to_pylist():
                    q,a=r[cols[0]],r[cols[1]]
                    reason=check([q,a],protected,set())
                    if reason=='queued':
                        h=digest(norm(q))
                        if h in existing: reason='existing'
                        elif h in seen: reason='repeat'
                        else: reason=math_check(a) if tag=='math' else code_check(r)
                        if reason in ('numeric_agreement','reported_pass'):
                            f.write(f'{tag}\t{i}\t{reason}\n')
                            seen.add(h)
                    totals[reason]+=1
                    i+=1
            report[tag]=dict(rows=i,counts=totals)
    con.close()
    (out/'evidence14.json').write_text(json.dumps(report,indent=2))
    print(report)

if __name__=='__main__':
    os.umask(0o077)
    run(*map(Path,sys.argv[1:]))
