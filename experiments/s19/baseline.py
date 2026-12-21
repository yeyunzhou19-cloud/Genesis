"""Matched training blocks and prefix resets. Test keys filter storage only."""
from sets19 import *
from count18 import Counter,defaultdict,contexts,predict
def main():
    samples={k:test(k).tolist() for k in DOCS}
    wanted={key for batch in samples.values() for a in batch for j in range(1,len(a)) for key in contexts(a,j)}
    table=defaultdict(Counter)
    rows=[]
    h=hashlib.sha256()
    for i,batch in enumerate(data().split(B),1):
        h.update(batch.numpy().tobytes())
        for a in batch.tolist():
            for j,c in enumerate(a[1:],1):
                if c<0:
                    break
                table[()][c]+=1
                for key in contexts(a,j):
                    if key in wanted:
                        table[key][c]+=1
        if i in STEPS:
            for doc,seqs in samples.items():
                r=predict(table,seqs)
                rows.append(dict(step=i,doc=doc,targets=sum(table[()].values()),digest=h.hexdigest(),**r))
            print(i,rows[-1],flush=True)
    write('counts.csv',rows)
if __name__=='__main__':
    main()
