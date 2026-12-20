"""Post-hoc independent test: two fresh control queries cost two of eight reviews."""
from evaluate_s9 import *
def controls(case,seed,count):
    g=torch.Generator().manual_seed(seed)
    p=torch.tensor([.90,.80,.70])
    ok=torch.rand(count,2,3,generator=g)<p
    if case=='inverted':
        ok=~ok
    if case=='copied':
        ok=(torch.rand(count,2,1,generator=g)<.70).expand(-1,-1,3)
    # A bank is accepted only if each control has a correct majority.
    return (ok.sum(2)>=2).all(1)

@torch.inference_mode()
def run(s):
    models=load(s)
    tab=table(s)
    rows=[]
    for case in ('standard','bad_history','copied','inverted','late_flip','shift','stale'):
        st,fresh,y=generate(1192047,2048,'inverted' if case=='late_flip' else case,tab)
        ok=controls(case,39108,2048)
        # Repeated method names below share the same held-out bank and budgets.
        for name in ('keep','vote_old','self_flip','direct8','direct6','control6','guard6'):
            n=6 if name.endswith('6') else 8
            idx=rank(st,models[0],'learned',n)
            accepted=torch.ones_like(ok)
            reviewed=0
            if name=='keep':
                new=st.answer
            elif name=='vote_old':
                new=st.votes.sum(-1)>=2
            elif name=='self_flip':
                new=st.answer^(risk(models[0],st.inputs)>.5)
            else:
                gated=name in ('control6','guard6')
                accepted=ok if gated else accepted
                # Slice first: rejected banks do not see any live answers.
                subset=State(*(f[accepted] for f in st))
                subreports=Reports(*(v[accepted] for v in fresh))
                actions=decisions(subset,subreports,models,idx[accepted])
                flip=actions['guarded' if name=='guard6' else 'standard']
                voted,log=commit(subset.answer,idx[accepted],flip)
                new=st.answer.clone()
                new[accepted]=voted
                assert torch.equal(undo(voted,log),subset.answer)
                reviewed=int(accepted.sum())*n+(2*len(ok) if gated else 0)
            c=counts(st.answer,new,y.current)
            rows.append(dict(seed=s,case=case,policy=name,bank_count=len(ok),
                   n=y.current.numel(),reviews=reviewed,blocked=int((~accepted).sum()),**c))
    return rows

if __name__=='__main__':
    with mp.get_context('fork').Pool(5) as pool:
        write('controls.csv',sum(pool.map(run,SEEDS),[]))
