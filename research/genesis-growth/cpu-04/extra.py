"""Exploratory new initializations on unused validation sets only."""
from stability import datasets, c, g, json, ProcessPoolExecutor

def run(seed):
    rows = []
    for name,(pool,val,_) in datasets().items():
        if name=='original':
            continue
        p = g.init(seed,2)
        g.train(p,c.batches(pool,701,300,32))
        g.train(p,c.batches(pool,702,c.MATCH,4))
        rows.append(dict(split=name,init=seed,**c.scores(p,c.queries(val))))
    return rows


if __name__=='__main__':
    with ProcessPoolExecutor(max_workers=6) as workers:
        print(json.dumps([r for pair in workers.map(run,range(101,113)) for r in pair],
                         indent=2,allow_nan=False))
