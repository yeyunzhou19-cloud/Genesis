"""Post-hoc replay: paired accuracy intervals and delayed latest-only baseline."""
from pipeline import *

@torch.inference_mode()
def replay():
    results=[]
    with (ROOT/(PREFIX+'summary.csv')).open() as f:
        ref={(r['case'],r['policy']):float(r['accuracy']) for r in csv.DictReader(f)}
    for case in ('mixed','drift','shared','late_fault'):
        keys,initial,events=stream(case)
        names=('guard','short','wait','redirect')
        stores={p:Memory(initial,SPEC[p][1]) for p in names}
        latest=initial.clone()
        hits={p:torch.zeros(B,dtype=torch.float64) for p in (*names,'delayed_latest')}
        for t,(y,_,_,q,live,_,_) in enumerate(events):
            idx,ok=route(keys,q,torch.nn.Identity())['guard']
            if t>=LAG:
                _,_,_,_,_,check,z=events[t-LAG]
                match=(keys==check[:,None]).all(-1)
                addr=match.long().argmax(1,keepdim=True)
                found=match.any(1,keepdim=True)
                latest[row,addr]=torch.where(found,z,latest[row,addr])
                for mem in stores.values():
                    mem.review(t,addr,found,z)
            hits['delayed_latest']+=(latest==y).sum(1)
            for p,mem in stores.items():
                mem.propose(t,idx,ok,live)
                hits[p]+=(mem.store.value==y).sum(1)
        for p,h in hits.items():
            score=round(h.mean().item()*100/(T*N),4)
            if p in names:
                assert score==ref[case,p]
            d=(h-hits['guard'])*100/(T*N)
            mean=d.mean().item()
            margin=1.96*d.std().item()/B**.5
            results.append(dict(case=case,policy=p,accuracy=score,minus_guard=round(mean,4),
                                lo=round(mean-margin,4),hi=round(mean+margin,4)))
    save('paired',results)
if __name__=='__main__':
    replay()
