"""Merge risk signals without granting training eligibility."""
import hashlib,csv,json,sys,os
from pathlib import Path
from collections import Counter
from match16 import PILOT

def combine(folder,pilot):
    if hashlib.sha256(pilot.read_bytes()).hexdigest()!=PILOT:raise ValueError('wrong pilot')
    bank={r['key']:r for r in map(json.loads,pilot.read_text().splitlines())}
    with (folder/'priority15.csv').open(encoding='utf-8-sig',newline='') as fp:
        prior=list(csv.reader(fp))[1:]
    if len(prior)!=600 or {r[1] for r in prior}!=set(bank):raise ValueError('priority coverage')
    matches=json.loads((folder/'matches.json').read_text())
    if set(matches)!={k for k,v in bank.items() if v['source'] in ('aya','coig','belle')}:raise ValueError('mismatch coverage')
    checks=list(map(json.loads,(folder/'final.jsonl').read_text().splitlines()))
    code={r['key']:r['flags'] for r in checks}
    if len(checks)!=120 or code.keys()!={k for k,r in bank.items() if r['source']=='code'}:raise ValueError('code coverage')
    flags=Counter()
    for k,v in code.items():
        if len(v)!=len(json.loads(bank[k]['tests'])) or not set(v)<=set('PEFNTM?'):raise ValueError('invalid flags')
        flags.update(v)
    new=[]
    for last,key,digest,area,signal in prior:
        payload=json.dumps(bank[key],ensure_ascii=False,sort_keys=True,allow_nan=False)
        if hashlib.sha256(payload.encode()).hexdigest()!=digest:raise ValueError('changed')
        if last not in ('0','1'):raise ValueError('priority')
        status='unchanged'
        if key in code:status='tests_returned' if set(code[key])=={'P'} else 'incomplete'
        if key in matches:
            votes=matches[key]
            if set(votes)!={'linear','trees'} or not set(votes.values())<={0,1}:raise ValueError('invalid result')
            status=['both_flag','disagree','not_flagged'][sum(votes.values())]
        high=last=='0' or status in ('incomplete','both_flag','disagree')
        new.append((0 if high else 1,key,digest,area,signal,status,code.get(key,'')))
    with (folder/'priority16.csv').open('x',encoding='utf-8-sig',newline='') as fp:
        w=csv.writer(fp)
        w.writerow(['优先级（0优先）','编号','内容摘要','主方向','上一轮','本轮','原测试结果'])
        w.writerows(sorted(new))
    return dict(checked=len(new),priority=sum(r[0]==0 for r in new),signals=Counter(r[5] for r in new),test_flags=flags,
        diagnostics=json.loads((folder/'stats.json').read_text()),training_approved=0)

if __name__=='__main__':
    os.umask(0o077)
    print(json.dumps(combine(*map(Path,sys.argv[1:])),indent=2))
