"""Evaluate fixed milestones from raw training snapshots or the archived shards."""
from study18 import *
from control12 import short_model
import io,math
ALL=KINDS+('ctm12',)
MILESTONES=(128,1024,5000)
RUNS=ROOT/'runs'
def write(file,rows):
    with (ROOT/file).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
def read(file):
    with (ROOT/file).open() as f:
        return list(csv.DictReader(f))

def load(k,step):
    name=f'{k}-{step}.pt'
    m=short_model(k) if k=='ctm12' else model(k)
    manifest=ROOT/'weights.sha256'
    if manifest.exists():
        hashes={p:h for h,p in (line.split() for line in manifest.read_text().splitlines())}
        data=b''.join(p.read_bytes() for p in sorted(RUNS.glob(name+'.?')))
        assert hashlib.sha256(data).hexdigest()==hashes[name]
        state=io.BytesIO(data)
    else:
        state=RUNS/name
    m.load_state_dict(torch.load(state,weights_only=True))
    return m.eval()

@torch.inference_mode()
def score(k,step):
    net=load(k,step)
    rows=[]
    chinese=torch.tensor([len(c)==1 and '\u4e00'<=c<='\u9fff' for c in vocab])
    for book in TEST:
        src=fragments(book,128)
        x,y=src[:,:-1],src[:,1:]
        logits=torch.cat([net(z) for z in x.split(16)])
        assert torch.isfinite(logits).all()
        bits=F.cross_entropy(logits.flatten(0,1),y.flatten(),reduction='none').view_as(y)/math.log(2)
        p=logits.argmax(-1)
        for i in range(len(src)):
            known=y[i]!=0
            han=chinese[y[i]]
            hit=p[i]==y[i]
            rows.append(dict(kind=k,step=step,book=book,fragment=i,
                known=int(known.sum()),correct=int((hit&known).sum()),han=int(han.sum()),
                han_correct=int((hit&han).sum()),comma=int(((p[i]==ids['，'])&known).sum()),
                unknown_guess=int(((p[i]==0)&known).sum()),bits=float(bits[i,known].sum())))
    return rows

def summarize(rows):
    out=[]
    for k,step in dict.fromkeys((r['kind'],int(r['step'])) for r in rows):
        for book in (*TEST,0):
            sub=[r for r in rows if r['kind']==k and int(r['step'])==step and (not book or int(r['book'])==book)]
            def total(key):
                return sum(float(r[key]) for r in sub)
            def pct(num,den):
                return round(100*total(num)/total(den),4)
            out.append(dict(kind=k,step=step,book=book,accuracy=pct('correct','known'),
                        han_accuracy=pct('han_correct','han'),comma_pct=pct('comma','known'),
                        unk_pct=pct('unknown_guess','known'),bpc=round(total('bits')/total('known'),5)))
    return out

def package():
    lines=[]
    for k in ALL:
        for step in MILESTONES:
            f=RUNS/f'{k}-{step}.pt'
            data=f.read_bytes()
            lines.append(hashlib.sha256(data).hexdigest()+'  '+f.name)
            size=524288
            for i in range(0,len(data),size):
                Path(str(f)+'.'+str(i//size)).write_bytes(data[i:i+size])
    (ROOT/'weights.sha256').write_text('\n'.join(lines)+'\n')

if __name__=='__main__':
    if '--pack' in sys.argv:
        package()
    rows=[]
    for k in ALL:
        for step in MILESTONES:
            rows.extend(score(k,step))
    write('fragments.csv',rows)
    write('test.csv',summarize(rows))
