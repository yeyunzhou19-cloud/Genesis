from evaluate_s9 import *
from summary_s9 import group,ratio,save
from statistics import mean

@torch.inference_mode()
def check(s):
    models=load(s)
    events=torch.load(OUT/f'events-{s}.pt',weights_only=True)
    assert set(events)==set(CASES_TEST)
    for case in CASES_TEST:
        st,rep,target=generate(900020,SIZE,case,table(s))
        idx=rank(st,models[0],'learned',8)
        # Perturb every inaccessible report and require all actions to remain identical.
        alt=rep.values.clone()
        mask=torch.ones_like(alt[:,:,0]).scatter_(1,idx,False)
        alt[mask]=~alt[mask]
        a=decisions(st,rep,models,idx)
        b=decisions(st,Reports(alt,rep.history),models,idx)
        assert all(torch.equal(a[k],b[k]) for k in a)
        new,log=commit(st.answer,idx,a['mixed'])
        restored=events[case].long()
        assert torch.equal(log,restored) and torch.equal(undo(new,restored),st.answer)
        # A later competing write to one reviewed record must invalidate rollback.
        conflict=new.clone()
        conflict[0,idx[0,0]]=~conflict[0,idx[0,0]]
        try:
            undo(conflict,restored)
        except ValueError:
            pass
        else:
            raise RuntimeError('stale rollback was accepted')
    return s

if __name__=='__main__':
    result=[]
    for k,g in group('controls',245,['case','policy']):
        for r in g:
            assert int(r['reviews'])<=8*int(r['bank_count'])
            assert int(r['after'])==int(r['before'])+int(r['fixed'])-int(r['damaged'])
        result.append(dict(**k,**{c:ratio(g,c,'n') for c in ('before','after','fixed','damaged')},
            blocked_pct=ratio(g,'blocked','bank_count'),
            mean_calls=round(mean(int(r['reviews'])/int(r['bank_count']) for r in g),4)))
    save('controls',result)
    with mp.get_context('fork').Pool(5) as pool:
        assert pool.map(check,SEEDS)==list(SEEDS)
    print('PASS: 245 follow-up rows, 35 inaccessible-report and reversible-write checks')
