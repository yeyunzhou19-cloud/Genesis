"""Reconcile human recommendations without granting rights or exporting training samples."""
import csv,json,sys,unicodedata
from collections import Counter
from pathlib import Path
from pilot14 import TARGETS,HEADER,digest,dump

def votes(path,bank):
    people=set()
    results={}
    with path.open(encoding='utf-8-sig',newline='') as f:
        table=csv.reader(f,strict=True)
        if next(table,None)!=HEADER:raise ValueError('review header')
        for row in table:
            if len(row)!=len(HEADER):raise ValueError('width')
            k,sha,area=row[:3]
            if k in results or k not in bank or bank[k]!=(sha,area):raise ValueError('duplicate or changed row')
            person,fact,instruction,rights,privacy,leak,decision,why=[x.strip() for x in row[3:]]
            if person:people.add(unicodedata.normalize('NFKC',person).strip().casefold())
            if decision not in ('','推荐','退修','淘汰'):raise ValueError('verdict')
            if not all(x.strip() for x in row[3:]):decision=''
            if decision=='推荐' and (any(x!='通过' for x in [fact,instruction,privacy,leak]) or rights in ('未知','待核','无','不明')):
                raise ValueError('unsupported recommendation')
            results[k]=decision
    if len(people)>1:raise ValueError('mixed reviewers')
    return people,results

def report(folder):
    bank={}
    for line in (folder/'pilot14.jsonl').read_text().splitlines():
        d=json.loads(line)
        if d['key'] in bank or d['train_allowed'] is not False:raise ValueError('invalid pilot')
        bank[d['key']]=(digest(dump(d)),d['area'])
    if len(bank)!=600:raise ValueError('incomplete pilot')
    a,x=votes(folder/'form14-A.csv',bank)
    b,y=votes(folder/'form14-B.csv',bank)
    if a&b:raise ValueError('same reviewer')
    status={k:Counter() for k in TARGETS}
    for k,(_,area) in bank.items():
        pair=x.get(k),y.get(k)
        state='待补审' if not all(pair) else ('分歧' if len(set(pair))>1 else '双人'+pair[0])
        status[area][state]+=1
    return {k:dict(target=v,pilot=sum(status[k].values()),review=status[k],train_allowed=False) for k,v in TARGETS.items()}

if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1])),ensure_ascii=False,indent=2))
