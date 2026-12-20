from collections import defaultdict
from statistics import mean
import csv

def group(path,count,fields):
    with open(path+'.csv') as f:
        data=list(csv.DictReader(f))
    assert len(data)==count
    groups=defaultdict(list)
    for r in data:
        groups[tuple(r[k] for k in fields)].append(r)
    for key,rows in groups.items():
        assert sorted(int(r['seed']) for r in rows)==[42,43,44,45,46]
        yield dict(zip(fields,key)),rows

def ratio(rows,a,b):
    return round(100*sum(int(r[a]) for r in rows)/sum(int(r[b]) for r in rows),4)

def save(name,rows):
    with open(name+'-summary.csv','w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def main():
    out=[]
    for k,g in group('calibration',70,['case','model']):
        out.append(dict(**k,original=round(100-ratio(g,'wrong','n'),4),
            retained_accuracy=round(100-ratio(g,'unsafe','retained'),4),
            brier=round(mean(float(r['brier']) for r in g),5),ece_pct=round(mean(float(r['ece']) for r in g)*100,3)))
    save('calibration',out)
    out=[]
    for k,g in group('selection',560,['case','budget','policy']):
        out.append(dict(**k,precision=ratio(g,'caught','selected'),recall=ratio(g,'caught','errors')))
    save('selection',out)
    out=[]
    for k,g in group('writeback',1225,['case','budget','policy','rule']):
        for r in g:
            assert int(r['before'])+int(r['fixed'])-int(r['damaged'])==int(r['after'])
            assert int(r['fixed'])+int(r['damaged'])==int(r['writes'])<=1024*int(r['budget'])
        out.append(dict(**k,**{v:ratio(g,v,'n') for v in ('before','after','fixed','damaged','writes')},
             accuracy_on_changed=ratio(g,'current_on_changed','actual_changes')))
    save('writeback',out)
    print('PASS: 70 calibration, 560 review and 1225 writeback rows')
if __name__=='__main__':
    main()
