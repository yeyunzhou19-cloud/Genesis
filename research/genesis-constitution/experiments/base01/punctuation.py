"""Secondary diagnostic only. Never change primary scores."""
import json
from baseline import core, check_full300
qs=json.loads((core/'benchmarks/full300/full300.json').read_text())['questions']
rows=[json.loads(x) for x in open('full300.jsonl')]
changed=[]
for q,r in zip(qs,rows,strict=True):
    assert q['id']==r['id']
    if q['check_type']!='exact' or r['passed'] is not False or r['finish']!='stop':
        continue
    a=r['answer'].strip()
    b=a.rstrip('。.!！')
    if b and b!=a and check_full300(q,b)['passed']:
        changed.append(q['id'])
print(json.dumps(changed))
