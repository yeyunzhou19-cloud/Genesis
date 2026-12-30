"""Re-score without running generated code. Only aggregate counts leave the server."""
import json,os,sys,hashlib
from pathlib import Path
from collections import Counter,defaultdict
from baseline import assess,core,check_answer,check_full300,BASE


def audit(name,summary):
    path=Path(name+'.jsonl')
    rows=[json.loads(x) for x in path.read_text().splitlines()]
    qs=json.loads((core/'benchmarks'/name/(name+'.json')).read_text())['questions']
    by_area=defaultdict(Counter)
    types=defaultdict(Counter)
    counts=Counter()
    assert len(set(q['id'] for q in qs))==len(rows)==len(qs)
    for q,row in zip(qs,rows,strict=True):
        assert row['id']==q['id']
        result=assess(q,row['answer'],row['finish'],check_answer if name=='quick60' else check_full300)
        assert result is row['passed']
        state='pending' if result is None else 'pass' if result else 'fail'
        for c in (counts,by_area[q['area']],types[q['check_type']]):
            c[state]+=1
            c['length']+=int(row['finish']=='length')
            c['empty']+=int(not row['answer'].strip())
            c['total']+=1
        if state=='pass' and row['finish']!='stop':
            raise ValueError('truncated pass')
    assert counts==Counter(summary[name])
    return dict(counts=counts,by_area=by_area,by_type=types,sha256=hashlib.sha256(path.read_bytes()).hexdigest())


if __name__=='__main__':
    summary=json.loads(Path('summary.json').read_text())
    assert summary['model']==BASE
    print(json.dumps(dict(summary=summary,**{k:audit(k,summary) for k in ('quick60','full300')}),indent=2))
