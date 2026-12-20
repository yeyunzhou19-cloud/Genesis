"""Paired, bank-level endpoint comparisons. Three-hop query is an external readout."""
from meta import (B, N, T, ROOT, SEEDS, CASES, POLICIES, Controller, Store,
                  episode, decisions, update, save, torch)

def follow(edges, hops):
    node = torch.arange(N).expand(B,-1)
    for _ in range(hops):
        node = edges.gather(1,node)
    return node

def endpoint(seed,case):
    model = Controller()
    model.load_state_dict(torch.load(ROOT/'runs'/f'gru-{seed}.pt',weights_only=True))
    model.eval()
    x,initial,orig,rounds = episode(case)
    actions = decisions(model,x)
    # Future probes cannot affect earlier actions.
    disturbed = x.clone()
    disturbed[:,T//2:] = 1-disturbed[:,T//2:]
    alt = decisions(model,disturbed)
    results = []
    for p,plan in actions.items():
        assert torch.equal(plan[:,:T//2],alt[p][:,:T//2])
        store = Store(initial)
        for t,(truth,idx,a,b) in enumerate(rounds):
            update(store,plan[:,t],idx,a,b)
        for hops in ([1,3] if case=='graph' else [1]):
            hits = follow(store.value,hops)==follow(truth,hops)
            results.append(hits.double().mean(1))
    return torch.stack(results).view(len(POLICIES),-1,B)

@torch.inference_mode()
def run():
    summary, per_seed = [],[]
    for case in (*CASES,'graph'):
        scores = torch.stack([endpoint(s,case) for s in SEEDS])*100
        for h in range(scores.shape[2]):
            for i,p in enumerate(POLICIES):
                z = scores[:,i,h]
                for seed,row in zip(SEEDS,z):
                    per_seed.append(dict(case=case,hops=1+2*h,policy=p,seed=seed,accuracy=round(row.mean().item(),6)))
                r = dict(case=case,hops=1+2*h,policy=p,accuracy=round(z.mean().item(),4))
                if p!='shuffle':
                    # Average model replicas before estimating sampling variation across banks.
                    delta = (scores[:,POLICIES.index('meta'),h]-z).mean(0)
                    margin = 1.96*delta.std().item()/B**.5
                    d = delta.mean().item()
                    r.update(meta_minus=round(d,4),lo=round(d-margin,4),hi=round(d+margin,4))
                else:
                    r.update(meta_minus='NA',lo='NA',hi='NA')
                summary.append(r)
    save('paired.csv',summary)
    save('endpoints.csv',per_seed)

if __name__=='__main__':
    run()
