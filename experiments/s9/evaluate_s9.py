"""S9 paired replay, calibration and reversible commits. Never use target in routing."""
from study import *
CASES_TEST=CASES[:-1]
SIZE=1024
def calibration(p,y):
    assert ((p>=0)&(p<=1)).all()
    err=0.
    for i in range(10):
        keep=(p*10).long().clamp_max(9)==i
        if keep.any():
            err+=abs(float((p[keep]-y[keep].float()).sum()))/y.numel()
    return dict(brier=float((p-y.float()).square().mean()),ece=err)

def commit(initial,idx,flip):
    # Sparse event record allows reversal without storing a second complete state.
    before=gather(initial,idx)
    after=before^flip
    changed=initial.clone().scatter_(1,idx,after)
    log=torch.stack([idx,before.long(),after.long()],-1)
    return changed,log

def undo(current,log):
    if not torch.equal(gather(current,log[:,:,0]),log[:,:,2].bool()):
        raise ValueError("Reviewed record changed since commit")
    return current.clone().scatter_(1,log[:,:,0],log[:,:,1].bool())

def decisions(st,review,models,idx):
    x,vote=read_selected(st,review,idx)
    ordinary=risk(models[1],x)
    robust=risk(models[2],x)
    return dict(majority=vote,standard=ordinary>.5,guarded=ordinary>.9,mixed=robust>.5,cautious=robust>.9)

def counts(old,new,y):
    before=old==y
    after=new==y
    return dict(before=int(before.sum()),after=int(after.sum()),fixed=int((~before&after).sum()),
                damaged=int((before&~after).sum()))

@torch.inference_mode()
def evaluate(s):
    models=load(s)
    tab=table(s)
    pre=[]; rankings=[]; writes=[]; events=[]
    for case in CASES_TEST:
        st,reports,target=generate(900020,SIZE,case,tab)
        y=target.current
        wrong=st.answer!=y
        p=risk(models[0],st.inputs)
        for name,q in [('margin',(1-st.confidence)/2),('learned',p)]:
            # Fixed coverage avoids comparing different abstention rates.
            idx=(q+st.tie*1e-6).topk(8).indices
            mask=torch.ones_like(wrong).scatter_(1,idx,False)
            pre.append(dict(seed=s,case=case,model=name,n=y.numel(),wrong=int(wrong.sum()),
                        retained=int(mask.sum()),unsafe=int((mask&wrong).sum()),**calibration(q,wrong)))
        for slots in (4,8,16,32):
            for policy in ('random','age','margin','learned'):
                idx=rank(st,models[0],policy,slots)
                assert (idx.sort(1).values.diff(dim=1)>0).all()
                bad=gather(wrong,idx)
                rankings.append(dict(seed=s,case=case,budget=slots,policy=policy,
                      selected=idx.numel(),errors=int(wrong.sum()),caught=int(bad.sum())))
                if slots!=8 and policy!='learned':
                    continue
                actions=decisions(st,reports,models,idx)
                for rule,flip in actions.items():
                    new,log=commit(st.answer,idx,flip)
                    assert torch.equal(undo(new,log),st.answer)
                    changed=target.current!=target.old
                    writes.append(dict(seed=s,case=case,budget=slots,policy=policy,rule=rule,
                        n=y.numel(),**counts(st.answer,new,y),actual_changes=int(changed.sum()),
                        current_on_changed=int(((new==y)&changed).sum()),writes=int(flip.sum())))
                    if slots==8 and policy=='learned' and rule=='mixed':
                        events.append((case,log.byte().cpu()))
    torch.save(dict(events),OUT/f'events-{s}.pt')
    return pre,rankings,writes

if __name__=='__main__':
    with mp.get_context('fork').Pool(5) as pool:
        groups=pool.map(evaluate,SEEDS)
    for i,name in enumerate(('calibration','selection','writeback')):
        write(name+'.csv',sum([r[i] for r in groups],[]))
