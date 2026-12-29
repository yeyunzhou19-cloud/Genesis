"""Report marginal means and matched changes in percentage points."""
import json
import statistics
import sys


def stats(rows):
    return (len(rows),*(round(100*statistics.mean(r[k] for r in rows),3) for k in ('new','old')),
            sum(r['new']<.90 for r in rows),sum(r['old']<.99 for r in rows))


def paired(rows,key,ref,value):
    def index(v):
        return {tuple(r[k] for k in ('split','init','pre','later','lr') if k!=key):r['new']
                for r in rows if r[key]==v}
    a,b = index(ref),index(value)
    if a.keys()!=b.keys():
        raise ValueError('incomplete pairs')
    d = [(b[i]-a[i])*100 for i in a]
    return round(statistics.mean(d),3),sum(x>0 for x in d),sum(x==0 for x in d),sum(x<0 for x in d)


if __name__=='__main__':
    with open(sys.argv[1] if len(sys.argv)>1 else 'results.json') as f:
        data = json.load(f)['rows']
    for split in ('original','fresh1','fresh2','combined'):
        rows = [r for r in data if (r['split']!='original' if split=='combined' else r['split']==split)]
        print(split,'(n, new %, old %, new <90%, old <99%)',stats(rows))
        for k in ('init','pre','later','lr'):
            ref = .003 if k=='lr' else 43
            for v in sorted({r[k] for r in rows}):
                print(k,v,stats([r for r in rows if r[k]==v]),
                      ('delta pp / wins / ties / losses',paired(rows,k,ref,v)) if v!=ref else '')
        if split!='combined':
            for r in rows:
                if r['new']<.90 or r['old']<.99:
                    print('flag',*(r[k] for k in ('init','pre','later','lr')),round(r['new']*100,2),round(r['old']*100,2))
