import gzip
from pipeline import *

def verify(prefix):
    with gzip.open(ROOT/(prefix+'rounds.csv.gz'),'rt') as f:
        rows=[{k:v if k in ('case','policy') else int(v) for k,v in r.items()} for r in csv.DictReader(f)]
    by={(r['seed'],r['case'],r['policy'],r['step']):r for r in rows}
    assert len(rows)==len(by)==len(SEEDS)*len(CASES)*len(SPEC)*T
    for (s,c,p,t),r in by.items():
        assert 0<=r['read']<=r['hit']<=r['present']<=B
        assert r['hit']+r['missing_accepted']<=r['accepted']<=B
        assert r['miswrite']<=r['writes']<=r['accepted']
        assert r['wrong_undo']<=r['undo']
        assert r['bad_audit']<=r['audited']
        assert r['correct']>=r['perfect']*N
        if p in ('wait','redirect'):
            assert r['writes']==0
        if c!='shared':
            assert r['bad_audit']==0
            assert r['undo']==r['wrong_undo']
        if t<=LAG:
            assert not (r['stale'] or r['audited'] or r['undo'])
        else:
            assert r['wrong_undo']<=by[s,c,p,t-LAG]['miswrite']
        if c=='near' and p in ('guard','project_guard','exact'):
            assert r['accepted']==0
        if c=='clean' and p in ('guard','project_guard','nearest','project','exact'):
            assert r['correct']==by[s,c,'oracle',t]['correct']
        if p=='project_guard':
            assert r['accepted']<=by[s,c,'guard',t]['accepted']
        if c in ('clean','onebit','near') and p=='guard':
            assert r['miswrite']==0
    with (ROOT/(prefix+'summary.csv')).open() as f:
        assert list(csv.DictReader(f))==[{k:str(v) for k,v in r.items()} for r in summary(rows)]
    print(prefix or 'main',len(rows),'rows passed')

def test_ledger():
    x=torch.zeros(B,N,dtype=torch.bool)
    yes=torch.ones(B,1,dtype=torch.bool)
    i=torch.zeros(B,1,dtype=torch.long)
    # Same bit written twice: a stale first check cannot erase a newer confirmation.
    m=Memory(x,'undo')
    m.propose(0,i,yes,yes)
    m.propose(1,i,yes,yes)
    stale,undo,good=m.review(3,i+1,yes,~yes)
    assert stale.all() and not undo.any() and m.store.value[:,0].all()
    m.review(4,i,yes,yes)
    assert (m.votes[:,0]==1).all()
    # A wrong address can be revoked without updating either vote history.
    m.propose(5,i+1,yes,yes)
    _,undo,_=m.review(8,i,yes,yes)
    assert undo.all() and not m.store.value[:,1].any() and (m.votes[:,1]==0).all()
    # No overlap between the S7 training and evaluation key spaces.
    for c in CASES:
        k,_,_=stream(c)
        assert ((k>0).sum(-1)%2==1).all()
        assert ((k[:,:,None]==k[:,None]).all(-1).sum(-1)==1).all()

if __name__=='__main__':
    assert __debug__
    test_ledger()
    verify('')
    verify('holdout-')
