"""Paired continuation from CTM step 5000. Reset AdamW in both arms."""
from sets19 import *
def fit(ticks):
    net=make('ctm')
    net.load_state_dict(torch.load(ROOT/'runs/ctm-5000.pt',weights_only=True))
    opt=torch.optim.AdamW(net.parameters(),lr=.001)
    batches=data().split(B)
    h=hashlib.sha256()
    trace=[]
    start=time.monotonic()
    for i,b in enumerate(batches[5000:6500],1):
        h.update(b.numpy().tobytes())
        x,y=parts(b)
        opt.zero_grad(set_to_none=True)
        z=depth.Model.forward(net,x,ticks)
        loss=F.cross_entropy(z.flatten(0,1),y.flatten())
        loss.backward()
        nn.utils.clip_grad_norm_(net.parameters(),1,error_if_nonfinite=True)
        opt.step()
        trace.append(dict(step=i,ticks=ticks,targets=int((y!=-100).sum()),loss=loss.item(),
            seconds=round(time.monotonic()-start,4),digest=h.hexdigest()))
        if i in (750,1500):
            torch.save(net.state_dict(),ROOT/'runs'/f'tick{ticks}-{i}.pt')
            print(ticks,i,trace[-1],flush=True)
    write(f'runs/tick{ticks}.csv',trace)
if __name__=='__main__':
    fit(int(sys.argv[1]))
