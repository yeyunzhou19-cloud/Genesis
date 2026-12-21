"""All tests use unmodified float32 weights. Each row is a matched 64-target fragment."""
from sets19 import *
import io,statistics
def jobs():
    for k in KINDS:
        for step in STEPS:
            yield k,step,'normal'
    for mode in ['no_write','ticks2','ticks4']:
        yield ('hybrid' if mode=='no_write' else 'ctm'),STEPS[-1],mode
    for k in ('tick1','tick2'):
        for step in (750,1500):
            yield k,step,'normal'
def load(k,step):
    stem=f'{k}-{step}.pt'
    m=make('ctm' if k.startswith('tick') else k)
    p=ROOT/'runs'/stem
    if (ROOT/'weights.sha256').exists():
        hashes={f:d for d,f in [line.split() for line in (ROOT/'weights.sha256').read_text().splitlines()]}
        raw=b''.join(a.read_bytes() for a in sorted(p.parent.glob(stem+'.?')))
        assert hashlib.sha256(raw).hexdigest()==hashes[stem]
        p=io.BytesIO(raw)
    m.load_state_dict(torch.load(p,weights_only=True))
    return m.eval()
def forward(m,k,mode,x):
    if mode=='no_write':
        return m(x,disable=True)
    if mode.startswith('ticks') or k.startswith('tick'):
        return depth.Model.forward(m,x,int(mode[-1] if mode.startswith('ticks') else k[-1]))
    return m(x)
@torch.inference_mode()
def score(k,step,mode):
    m=load(k,step)
    rows=[]
    times=[]
    for doc in DOCS:
        batch=test(doc)
        x,y=parts(batch)
        def run(x):
            return forward(m,k,mode,x)
        check=x[:4].clone()
        check[:,9:]=(check[:,9:]+1)%s.V
        torch.testing.assert_close(run(check)[:,:9],run(x[:4])[:,:9])
        t=time.monotonic()
        z=torch.cat([run(b) for b in x.split(32)])
        times.append(time.monotonic()-t)
        assert torch.isfinite(z).all()
        bits=F.cross_entropy(z.flatten(0,1),y.flatten(),reduction='none').reshape_as(y)/math.log(2)
        pred=z.argmax(-1)
        known=y!=0
        han=torch.tensor([len(c)==1 and '\u4e00'<=c<='\u9fff' for c in vocab])[y]
        rare=han&(y>500)
        hit=pred==y
        metrics=dict(known=known,correct=hit&known,han=han,han_hit=hit&han,
            rare=rare,rare_hit=rare&hit,other_hit=han&~rare&hit,comma=known&(pred==s.ids['，']),
            unknown=known&(pred==0),bits=bits.double()*known)
        values={name:v.reshape(128,64).sum(1).tolist() for name,v in metrics.items()}
        for j in range(128):
            rows.append(dict(kind=k,step=step,mode=mode,doc=doc,fragment=j,**{n:v[j] for n,v in values.items()}))
    print(k,step,mode,round(statistics.median(times),3),flush=True)
    return rows
def summarize(rows):
    output=[]
    for k,step,mode in dict.fromkeys((a['kind'],int(a['step']),a['mode']) for a in rows):
        for doc in (*DOCS,0):
            group=[a for a in rows if (a['kind'],int(a['step']),a['mode'])==(k,step,mode)
                   and (int(a['doc'])==doc if doc else int(a['doc']) in TEST)]
            assert len(group)==(128 if doc else 256)
            def total(n):
                return sum(float(a[n]) for a in group)
            def pct(n,d):
                return round(100*total(n)/total(d),4)
            output.append(dict(kind=k,step=step,mode=mode,doc=doc,accuracy=pct('correct','known'),
                han=pct('han_hit','han'),rare=pct('rare_hit','rare'),
                common=round(100*total('other_hit')/(total('han')-total('rare')),4),
                bpc=round(total('bits')/total('known'),5),comma=pct('comma','known'),unk=pct('unknown','known')))
    return output
def pack():
    lines=[]
    for k,step in dict.fromkeys((k,i) for k,i,_ in jobs()):
        p=ROOT/'runs'/f'{k}-{step}.pt'
        raw=p.read_bytes()
        lines.append(hashlib.sha256(raw).hexdigest()+'  '+p.name)
        size=524288
        assert len(raw)<=size*10
        for i,start in enumerate(range(0,len(raw),size)):
            Path(str(p)+f'.{i}').write_bytes(raw[start:start+size])
    (ROOT/'weights.sha256').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':
    if '--pack' in sys.argv:
        pack()
    rows=[a for job in jobs() for a in score(*job)]
    write('fragments.csv',rows)
    write('summary.csv',summarize(rows))
