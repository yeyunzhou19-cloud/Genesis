import glob,json
for p in sorted(glob.glob('*.log')):
 rows=[json.loads(l) for l in open(p) if l.startswith('{')]
 if not rows:print(p,open(p).read()[-130:]);continue
 r=rows[-1]
 print(p,*[round(r.get(k,0),4) for k in ('step','position','exact','seconds','rss_kib')])
