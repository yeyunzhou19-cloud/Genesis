"""Validate archived rows, S12 overlap and S7 compact inference on the original inputs."""
import gzip
from adaptive import *
from replay import ex, problems

def read(path):
    with (gzip.open(str(path)+'.gz','rt') if path.name.endswith('rounds.csv') else path.open()) as f:
        return list(csv.DictReader(f))

def check(prefix):
    rows = [{k:v if k=='case' else int(v) for k,v in row.items() if v!=''}
            for row in read(ROOT/(prefix+'rounds.csv'))]
    index = {(r['case'],r['seed'],r['step']):r for r in rows}
    assert len(index)==len(rows)==len(CASES)*len(SEEDS)*T
    for case in CASES:
        for seed in SEEDS:
            for step in range(1,T+1):
                r = index[case,seed,step]
                assert all(0<=r[p]<=N*B for p in RULES)
                assert 0<=r['both']<=min(r['world'],r['source'])<=B
                if step<=LAG:
                    assert len({r[p] for p in RULES})==1
                if case in ('source','both'):
                    ref = index['stable' if case=='source' else 'world',seed,step]
                    assert all(ref[p]==r[p] for p in (*RULES,'world'))
                if case=='mixed':
                    for p in RULES:
                        assert 0<=r[p]-r[p+'_moving']<=B*N//2
    summary = summarize(rows)
    got = read(ROOT/(prefix+'summary.csv'))
    assert len(got)==len(summary)
    for a,b in zip(got,summary):
        assert {k:v for k,v in a.items() if v}=={k:str(v) for k,v in b.items()}
    if prefix!='fresh-':
        prior = read(ROOT.parent/'s12'/(prefix+'summary.csv'))
        for old,new in [('normal','stable'),('fault','source'),('drift','both'),('noisy','noisy'),('joint','joint')]:
            for policy,col in [('audit','latest'),('tally','tally')]:
                value, = [z['last20'] for z in prior if z['case']==old and z['policy']==policy]
                assert float(value)==next(z[col] for z in summary if z['case']==new)
    print(prefix or 'primary',len(rows),'PASS')

@torch.inference_mode()
def compact():
    prior = read(ROOT.parent/'s7'/'prune.csv')
    for seed in SEEDS:
        m = ex.Net('slots8',seed).eval()
        m.load_state_dict(torch.load(ROOT.parent/'s7'/'runs'/f'compact-{seed}.pt',weights_only=True))
        assert sum(p.numel() for p in m.parameters())==139
        for cond in ('clean','repeat'):
            x,y = problems(4,cond)
            hits = (m(x).argmax(1)==y).view(-1,4)
            ref, = [r for r in prior if r['model']=='compact' and r['condition']==cond and
                    int(r['seed'])==seed and int(r['batch'])==1]
            assert int(hits.all(1).sum())==int(ref['exact'])
            assert int(hits.sum())==int(ref['correct'])
    print('S7 compact: 10/10 endpoint counts matched')

if __name__=='__main__':
    assert __debug__
    compact()
    for prefix in ('fresh-','','holdout-'):
        check(prefix)
