"""Check no future feedback reaches a prediction, and evaluate the random-time test."""
from streams import *
from aggregate_s8 import read,output,group,pct
from statistics import mean,median
@torch.inference_mode()
def check():
    g=torch.Generator().manual_seed(77)
    past=torch.randint(2,(16,3,H),generator=g).float()
    f=torch.randint(2,(T,16,3),generator=g).float()
    for s in SEEDS:
        net=load(s)
        table=torch.load(OUT/f'table-{s}.pt',weights_only=True)
        assert table.shape==(256,)
        torch.testing.assert_close(net(BANK),table)
        assert codes(BANK).equal(torch.arange(256))
        for lag in (1,5,99):
            seq=histories(past,f,lag)
            for i in range(T):
                cut=max(0,i-lag+1)
                expected=torch.cat([past,f[:cut].permute(1,2,0)],2)[:,:,-H:]
                assert torch.equal(seq[i],expected)
                altered=f.clone()
                altered[cut:]=1-altered[cut:]
                assert torch.equal(histories(past,altered,lag)[:i+1],seq[:i+1])
    raw=read('random',210)
    result=[]
    for key,rows in group(raw,['regime','lag','method']):
        count=lambda k:sum(int(r[k]) for r in rows)
        total=B*5
        hit=count('within16')
        assert count('pre_alarm')+hit<=count('ever')<=total
        if key['lag']=='99':
            assert count('ever')==0
        result.append(dict(**key,first4=pct(count('hits0')/(4*total)),
            next4=pct(count('hits4')/(4*total)),last8=pct(count('hits8')/(8*total)),
            avg16=pct(sum(count(k) for k in ('hits0','hits4','hits8'))/(16*total)),
            early_pct=pct(count('pre_alarm')/total),first_in16=pct(hit/total),
            ever_pct=pct(count('ever')/total),conditional_delay=round(count('post_delay_sum')/hit,3) if hit else ''))
    output('random-summary',result)
    for key,rows in group(read('timing',30),['batch','method']):
        print(key,median(float(r['us']) for r in rows))
    print('PASS: all 256 table codes, 600 causal prefix tests and alarm accounting')
if __name__=='__main__':
    check()
