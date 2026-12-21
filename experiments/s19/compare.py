from evaluate import *
def paired(rows):
    from collections import defaultdict
    by=defaultdict(dict)
    for a in rows:
        by[a['kind'],int(a['step']),a['mode'],int(a['doc'])][int(a['fragment'])]=a
    def key(k,i=STEPS[-1],mode='normal'):
        return k,i,mode
    pairs=[(key(k),key(k,5000)) for k in KINDS]
    pairs+=[(key('weighted'),key('gru')),(key('hybrid'),key('ctm')),
        (key('hybrid'),key('hybrid',mode='no_write')),
        (key('ctm',mode='ticks2'),key('ctm')),(key('ctm',mode='ticks4'),key('ctm')),
        (key('tick2',1500),key('tick1',1500)),(key('tick2',750),key('tick1',1500))]
    out=[]
    for a,b in pairs:
        for doc in DOCS:
            aa=by[(*a,doc)]
            bb=by[(*b,doc)]
            assert aa.keys()==bb.keys()==set(range(128))
            for num,den in [('correct','known'),('han_hit','han'),('rare_hit','rare'),('bits','known')]:
                assert all(aa[j][den]==bb[j][den] for j in aa)
                diffs=[float(aa[j][num])-float(bb[j][num]) for j in aa]
                counts=[int(aa[j][den]) for j in aa]
                d=sum(diffs)/sum(counts)
                e=1.96*statistics.stdev([v-d*n for v,n in zip(diffs,counts)])/(128**.5*statistics.mean(counts))
                scale=1 if num=='bits' else 100
                out.append(dict(a='-'.join(map(str,a)),b='-'.join(map(str,b)),doc=doc,
                    metric=num,diff=round(d*scale,5),lo=round((d-e)*scale,5),hi=round((d+e)*scale,5)))
    return out
@torch.inference_mode()
def timing():
    x=test(VAL)[:32,:-1]
    m=load('ctm',STEPS[-1])
    samples=[]
    for i in range(13):
        modes=['normal','ticks2','ticks4']
        for mode in modes[i%3:]+modes[:i%3]:
            t=time.perf_counter()
            forward(m,'ctm',mode,x)
            elapsed=time.perf_counter()-t
            if i:
                samples.append(dict(repeat=i,mode=mode,targets=x.numel(),ms=round(elapsed*1000,5)))
    return samples
def count_scores():
    out=[]
    for i in STEPS:
        for doc in (0,NEW):
            group=[r for r in read('counts.csv') if int(r['step'])==i and (int(r['doc'])==NEW)==bool(doc)]
            def total(k):
                return sum(int(r[k]) for r in group)
            out.append(dict(step=i,doc=doc,accuracy=round(100*total('correct')/total('known'),4),
                han=round(100*total('han_correct')/total('han'),4),
                bpc=round(sum(int(r['known'])*float(r['bpc']) for r in group)/total('known'),5)))
    return out
if __name__=='__main__':
    write('paired.csv',paired(read('fragments.csv')))
    write('timing.csv',timing())
    write('count_summary.csv',count_scores())
