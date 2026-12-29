"""Offline answer checks for the closed questions in batch four. No review votes."""
import argparse
import json
from datetime import datetime, timedelta
from pathlib import Path

HERE=Path(__file__).parent

def expectations():
    start=datetime(2027,1,29)
    business=start
    remaining=3
    while remaining:
        business+=timedelta(days=1)
        if business.weekday()<5:
            remaining-=1
    def files(requested):
        return ','.join(sorted(set('ABDF') & set('BCDE') & set(requested))) or 'NONE'
    def state(statuses):
        return 'stopped' if all(x=='stopped' for x in statuses) else 'pending'
    def vendor(count):
        return '甲' if 60+4*count<6*count else '乙'
    def rooms(confirmed):
        return confirmed if confirmed else 'UNKNOWN'
    def shift(hours):
        return (datetime(2027,3,1,0,20)+timedelta(hours=hours)).strftime('%Y-%m-%d %H:%M')
    events=[('A',True),('B',True),('A',True),('C',True),('B',False),('D',True)]
    active=dict(events)
    return {
        'v01a':(start+timedelta(days=3)).date().isoformat(),'v01b':business.date().isoformat(),
        'v02a':f'{54/(84-12):.1%}','v02b':f'{54/84:.1%}',
        'v03a':files('ABDE'),'v03b':files('CEF'),
        'v04a':state(['stopped','stopping','stopped']),'v04b':state(['stopped']*3),
        'v05a':{'id':'007','member':False},'v05b':{'count':12,'member':False},
        'v06a':vendor(30),'v06b':vendor(31),
        'v07a':rooms('F3'),'v07b':rooms(None),
        'v08a':shift(-5),'v08b':shift(8),
        'v09a':str(sum(active.values())),'v09b':str(len(active))
    }

def unique_object(pairs):
    if len(dict(pairs))!=len(pairs):
        raise ValueError('repeated JSON key')
    return dict(pairs)

def matches(key,answer):
    expected=expectations()[key]
    if not isinstance(answer,str):
        return False
    if isinstance(expected,str):
        return answer.strip()==expected
    try:
        obj=json.loads(answer,object_pairs_hook=unique_object)
    except (ValueError,RecursionError):
        return False
    return (type(obj) is dict and set(obj)==set(expected)
            and all(type(obj[k]) is type(v) and obj[k]==v for k,v in expected.items()))

def score(rows,field):
    ids=set(expectations())
    found={}
    for r in rows:
        key=r['id']
        if key not in ids:
            continue
        if key in found:
            raise ValueError('duplicate id '+key)
        found[key]=matches(key,r[field])
    if found.keys()!=ids:
        raise ValueError('missing ids '+str(sorted(ids-set(found))))
    return {'field':field,'checked':len(ids),'passed':sum(found.values()),
            'failed':sorted(i for i in found if not found[i])}

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('file',nargs='?',type=Path,default=HERE/'targets.json')
    parser.add_argument('--field',choices=['example','draft','revision','chosen'],default='example')
    args=parser.parse_args()
    result=score(json.loads(args.file.read_text(encoding='utf8')),args.field)
    print(json.dumps(result))
    raise SystemExit(int(bool(result['failed'])))
