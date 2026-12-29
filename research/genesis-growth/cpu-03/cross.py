"""Exploratory follow-up: fixed two-layer architecture, validation only."""
from concurrent.futures import ProcessPoolExecutor
import json
from capacity import g, split, queries, batches, scores, MATCH


def crossed(parent_seed):
    pool,val,_ = split()
    bank = queries(val)
    parent = g.init(parent_seed,2)
    g.train(parent,batches(pool,parent_seed+100,g.PRE,32))
    results = []
    for stream_seed in g.SEEDS:
        p = g.expand_copy(parent)
        g.train(p,batches(pool,stream_seed+200,MATCH,4))
        results.append(dict(parent=parent_seed,stream=stream_seed,**scores(p,bank)))
    return results


if __name__=='__main__':
    with ProcessPoolExecutor(max_workers=4) as pool:
        print(json.dumps(list(pool.map(crossed,g.SEEDS)),indent=2,allow_nan=False))
