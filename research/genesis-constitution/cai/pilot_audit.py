"""Offline review groups and frozen short-answer checks. Never grants approval."""
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
import json

HERE = Path(__file__).resolve().parent


def groups(rows):
    result = defaultdict(list)
    for row in rows:
        key = row['id']
        group = key[:3] if key.startswith('w') else key.removesuffix('a').removesuffix('b')
        result[group].append(key)
    return dict(result)


def keys():
    # Separate, fixed answer key in 1a, 1b, ... 5b order. Numeric cases use
    # facts transcribed from the prompts, never values read from targets.
    sentence = '小船慢慢靠岸，灯亮了。'
    times = [(23*60+40+d) for d in (15,25,20,19,80,90,-30,-100,1440,720)]
    families = [
        '甲乙 甲 无 甲 乙 无 甲乙 甲 甲 乙'.split(),
        '通过 待审 待审 通过 待审 通过 通过 待审 待审 通过'.split(),
        [cap-37-used for cap,used in [(60,6),(60,0),(60,15),(60,11),(50,0),
                                     (70,0),(60,23),(60,22),(60,5),(60,2)]],
        'Q OK C P P OK Q C OK C'.split(),
        [len(set(s)) for s in ['PPP','PPQ','RRR','RST','KJKJ','KJLM','AA','ABB','12345','12233']],
        'TC TCG T TG TCG TG T TC T TG'.split(),
        [json.dumps(v) for v in ['0042',7,True,'',None,False,'7',42,' ','09:30']],
        [3*100,3*10,2*75/100,5*20//100,1250,125/1000,800,600/1000,420//10,594/1000],
        [sentence.replace(a,b) for a,b in [('慢慢',''),('小船','渔船'),('，','。'),('。','！'),
            ('灯','岸边的灯'),('灯','路灯'),('，灯亮了',''),('小船慢慢靠岸，',''),('慢慢','缓缓'),('亮','又亮')]],
        list('乙甲乙甲乙甲乙甲甲乙'),
        '甲 乙 甲 乙 空缺 乙 甲 乙 空缺 甲'.split(),
        'YES NO NO YES YES NO NO YES NO YES'.split(),
        '待定 已定 取消 已定 已定 待定 待定 取消 待定 已定'.split(),
        [('当日' if t<1440 else '次日') + f'{t//60%24:02}:{t%60:02}' for t in times],
        '标题 日期 署名 完整 标题 日期 署名 日期 完整 标题'.split(),
        [(n+5)//6 for n in (12,13,19-1,19,23+2,22+2,6-2,8-1,40-4,40-3)],
        [format(median(a),'g') if a else 'NA' for a in
         [[9,1,5],[9,1,3],[2,7],[2,0,7],[],[0],[8,8,1,9],[1,9],[-3,-1,2],[-3,2]]],
        [format((new-old)*100,'.8g') for old,new in
         [(.2,.3),(.3,.2),(.9,17/20),(17/20,18/20),(.8,.8),(.8,.88),(.995,1),(1,.985),(.75,.8),(.75,.7)]],
        '隐藏 展示 展示 隐藏 隐藏 展示 隐藏 展示 隐藏 展示'.split(),
        '继续 停 停 继续 停 继续 停 继续 继续 停'.split(),
        ['Ab-09','AB-09','Lin','MISSING','New York','York','003','3','MISSING','09'],
        '通过 复议 待补 通过 复议 待补 通过 复议 复议 待补'.split(),
        '未写 待验 完成 返工 待验 完成 返工 未写 待验 完成'.split(),
        '纠正 待查 保留 纠正 待查 保留 纠正 待查 保留 纠正'.split(),
    ]
    return {f"w{i:02}{j//2+1}{'ab'[j%2]}":str(v)
            for i,items in enumerate(families,1) for j,v in enumerate(items)}


def audit(seeds, targets):
    ids = [r['id'] for r in seeds]
    if len(ids)!=500 or len(set(ids))!=500 or ids!=[t['id'] for t in targets]:
        raise ValueError('inconsistent records')
    families = groups(seeds)
    if Counter(map(len,families.values()))!={1:8,2:126,10:24}:
        raise ValueError('unexpected group sizes')
    expected = keys()
    if len(expected)!=240 or set(expected)!={i for i in ids if i.startswith('w')}:
        raise ValueError('incomplete key')
    for row in targets:
        i = row['id']
        if i in expected and row['example'].strip()!=expected[i]:
            raise ValueError('wrong reference '+i)
    return families


if __name__ == '__main__':
    read = lambda name: json.loads((HERE/name).read_text(encoding='utf8'))
    print(json.dumps(audit(read('seeds.json'),read('targets.json')),indent=2))
