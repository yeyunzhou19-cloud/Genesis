"""Assign up to 50 review positions per source and stratum, without raw content."""
import csv,random,sys
from pathlib import Path
from collections import Counter,defaultdict

def draw(folder):
    buckets=defaultdict(list)
    counts=Counter()
    rng=random.Random(1301)
    with (folder/'queue.tsv').open() as f:
        for r in csv.DictReader(f,delimiter='\t'):
            key=(r['source'],r['stratum'])
            counts[key]+=1
            group=buckets[key]
            if len(group)<50: group.append(r['row'])
            else:
                j=rng.randrange(counts[key])
                if j<50: group[j]=r['row']
    with (folder/'review13.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['来源','分层','从零开始的行号','许可依据','隐私','语言','事实或答案核查','意见','理由'])
        for (name,stratum),ids in sorted(buckets.items()):
            for i in ids: w.writerow([name,stratum,i]+['']*6)
    return sum(map(len,buckets.values()))

if __name__=='__main__':print(draw(Path(sys.argv[1])))
