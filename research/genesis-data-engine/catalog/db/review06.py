"""Private, read-only two-reviewer workflow for round 05 thinking items."""
import csv,json,sqlite3,sys,unicodedata
from pathlib import Path
from warehouse import digest,dump

HEADER=['编号','版本摘要','能力','问题','参考答案','标准','评审人','结论','理由']


def bank(path):
    db=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
    try:
        rows={}
        for k,p in db.execute("""SELECT i.id,i.payload FROM item i JOIN audit04 a ON a.id=i.id
             JOIN artifact t ON t.id=i.artifact WHERE t.id='thinking04' AND t.revision='05'
             AND i.purpose='candidate' AND a.grade='B' ORDER BY i.id"""):
            d=json.loads(p)
            rows[k]=[k,digest(dump(d)),d['focus'],d['prompt'],d['example'],d['criterion']]
        if len(rows)!=24: raise ValueError('expected all 24 round 05 candidates')
        return rows
    finally:
        db.close()


def forms(rows,out):
    out.mkdir(mode=0o700)
    for label in 'AB':
        with (out/(label+'.csv')).open('x',encoding='utf-8-sig',newline='') as f:
            writer=csv.writer(f)
            writer.writerow(HEADER)
            for key in sorted(rows,key=lambda k:digest(label+k)):
                writer.writerow(rows[key]+['','',''])


def read(path,rows):
    votes={}
    names=set()
    with path.open(encoding='utf-8-sig',newline='') as f:
        table=csv.reader(f,strict=True)
        if next(table,None)!=HEADER: raise ValueError('header')
        for row in table:
            if len(row)!=9 or row[0] not in rows or row[0] in votes:
                raise ValueError('invalid or duplicate item')
            k=row[0]
            name,vote,reason=(s.strip() for s in row[-3:])
            name=unicodedata.normalize('NFKC',name).casefold().strip()
            if name: names.add(name)
            if row[:6]!=rows[k]: votes[k]='stale'
            elif not (name and vote and reason): votes[k]='missing'
            elif vote not in ('推荐','退修','淘汰'): raise ValueError(k+' invalid verdict')
            else: votes[k]=vote
    if len(names)>1: raise ValueError('mixed reviewers')
    return names,votes


def check(rows,a,b):
    left,x=read(a,rows)
    right,y=read(b,rows)
    if left & right: raise ValueError('same reviewer')
    result={key:[] for key in ['版本不符','漏评','分歧','一致推荐','一致退修','一致淘汰']}
    for k in rows:
        pair=x.get(k,'missing'),y.get(k,'missing')
        if 'stale' in pair: result['版本不符'].append(k)
        if 'missing' in pair: result['漏评'].append(k)
        if set(pair)&{'stale','missing'}: continue
        result['一致'+pair[0] if pair[0]==pair[1] else '分歧'].append(k)
    return result


if __name__=='__main__':
    source,*args=map(Path,sys.argv[1:])
    rows=bank(source)
    if len(args)==1: forms(rows,args[0])
    elif len(args)==2: print(json.dumps(check(rows,*args),ensure_ascii=False,indent=2))
    else: raise SystemExit('review06.py snapshot.db NEW_DIRECTORY | snapshot.db A.csv B.csv')
