"""Offline, review-only extension of the fifth round."""
import json,sys
from pathlib import Path
from itertools import permutations
from warehouse import add,digest,dump
from audit04 import ROOT,build


def tasks():
    for line in (ROOT/'language07.txt').read_text().splitlines():
        skill,q,a,c=line.split('|')
        yield dict(skill=skill,group=skill,prompt=q,example=a,criterion=c,verification='editorial')
    for i in range(8):
        def checked(skill,group,q,v,w):
            if v!=w: raise ValueError(q)
            return dict(skill=skill,group=group,prompt=q+'只输出结果。',example=str(v),verification='crosscheck')
        n=17+4*i
        if i%2:
            yield checked('数学','mean',f'三个数的平均数为{n}，其中两个为{n-2}和{n+7}，第三个数是多少？',
                          n-5,next(x for x in range(100) if (x+n-2+n+7)/3==n))
        else:
            yield checked('数学','sum',f'从{n}到{n+10}的所有整数之和是多少？含两端。',
                          (n+5)*11,sum(range(n,n+11)))
        xs=[i-3,2-i,i+4,-1,2,i]
        if i%2:
            yield checked('编程','slice',f'Python 3 中 print({xs}[1::2]) 打印什么？',
                          xs[1::2],[xs[1],xs[3],xs[5]])
        else:
            yield checked('编程','filter',f'Python 3 中 print(sum(x for x in {xs} if x > 0)) 打印什么？',
                          sum(x for x in xs if x>0),sum(max(0,x) for x in xs))
        a,b,c,d=list(permutations('甲乙丙丁'))[i*3]
        clues=f'{b}紧跟在{a}后面，{d}排在{c}之后，{b}排在{c}之前'
        orders=[''.join(p) for p in permutations('甲乙丙丁')
                if p.index(b)==p.index(a)+1 and p.index(c)<p.index(d) and p.index(b)<p.index(c)]
        yield checked('逻辑推理','order',f'甲乙丙丁各排一次。{clues}。从前到后连写四个字。',
                      a+b+c+d,''.join(orders))


def extend(db):
    if db.execute("select count(*) from item where artifact='math05'").fetchone()[0]!=48:
        raise ValueError('round 05 required')
    rows=list(tasks())
    db.execute("insert into artifact values('general07','Genesis','07','round07.py+language07.txt',?)",(digest(dump(rows)),))
    for i,d in enumerate(rows):
        add(db,f'general07:{i:02}','general07','general07:'+d['group'],'candidate',d['prompt'],d,['unreviewed','rights_pending'])
    db.execute('DROP TABLE audit04')


if __name__=='__main__':
    print(json.dumps(build(Path(sys.argv[1]),Path(sys.argv[2]),extend),sort_keys=True,indent=2))
