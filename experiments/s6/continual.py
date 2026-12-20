"""Task A reads the value; task B asks for the complement via an explicit query flag."""
from experiment import *
POLICIES=('none','fixed','auto')
def adapt(job):
    policy,s=job
    m=load_model('joint8',s)
    opt=optimizer(m)
    rng=torch.Generator().manual_seed(900+s)
    old_rng=torch.Generator().manual_seed(300+s)
    replay_rng=torch.Generator().manual_seed(1500+s)
    pairs=[batch(old_rng) for _ in range(8)]
    old_x,old_y=[torch.cat(v) for v in zip(*pairs)]
    trace=[]
    h=hashlib.sha256()
    for i in range(200):
        if i%10==0:
            with torch.no_grad():
                good=int((m(old_x[:64]).argmax(1)==old_y[:64]).sum())
            replay=policy=='fixed' or (policy=='auto' and good<61)
            trace.append([i,good,int(replay)])
        x,y=batch(rng,task=1)
        h.update(x.numpy().tobytes()+y.numpy().tobytes())
        ix=torch.randint(64,256,(8,),generator=replay_rng)
        if replay:
            x=torch.cat((x,old_x[ix]))
            y=torch.cat((y,old_y[ix]))
        update(m,opt,x,y)
    tag=f'{policy}-{s}'
    torch.save(m.state_dict(),OUT/(tag+'.pt'))
    (OUT/(tag+'.json')).write_text(json.dumps(dict(trace=trace,stream=h.hexdigest()))+'\n')
    print(tag,flush=True)

if __name__=='__main__':
    with mp.get_context('fork').Pool(5) as pool:
        pool.map(adapt,[(p,s) for p in POLICIES for s in SEEDS],chunksize=1)
