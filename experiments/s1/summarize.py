import csv,json,statistics as stats
from pathlib import Path
with open('metrics.csv','w',newline='') as f:
 w=csv.writer(f)
 w.writerow(['model','seed','step','position_pct','exact_count_2048','exact_pct','first4_pct','last4_pct','tick1_pct','tick4_pct','tick8_pct','tick8_exact_count','seconds_including_eval','rss_mib'])
 for kind in ['ctm','lstm']:
    a=[]
    for seed in [42,43,44]:
        rows=[json.loads(l) for l in Path(f'small_{kind}_{seed}.log').read_text().splitlines() if l.startswith('{')]
        assert [r['step'] for r in rows]==[1,100,250,500,1000]
        for r in rows:
            pos=r['by_position']
            data=[r['position']*100,r['exact'],r['exact']*100/2048,stats.mean(pos[:4])*100,stats.mean(pos[-4:])*100,*[r['tick'][i]*100 for i in [0,3,7]],r['final_exact'],r['seconds'],r['rss_kib']/1024]
            w.writerow([kind,seed,r['step'],*[round(v,5) for v in data]])
        a.append(data)
    print(kind,[round(stats.mean(v),5) for v in zip(*a)])
