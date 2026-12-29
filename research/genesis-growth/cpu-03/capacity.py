"""Depth versus longer training on a branching lookup task. CPU only."""
import importlib.util
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

source = Path(__file__).resolve().parents[1] / 'cpu-01' / 'growth.py'
spec = importlib.util.spec_from_file_location('growth_local',source)
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
np = g.np
g.T = 9
CHILD = 1000
MATCH = round(CHILD*g.cost(3)/g.cost(2))
LONG = MATCH*2
PARENT_CHECKS = [500,CHILD,MATCH,MATCH+MATCH//2,LONG]
CHILD_CHECKS = [500,CHILD]


def split():
    # Uniform unique sequences without constructing all 8^8 rows.
    ids = np.random.default_rng(43817).choice(8**8,65536+2048,replace=False)
    pool = ((ids[:,None] >> (3*np.arange(8))) & 7).astype(np.int16)
    return pool[2048:],pool[1024:2048],pool[:1024]


def encode(x,q):
    rows = np.arange(len(x))
    branch = x[rows,q%2]%2
    side = x[rows,2+branch]%2
    idx = np.where(q<2,q,4+2*branch+side)
    return np.column_stack([x,8+q]),x[rows,idx]


def queries(pool):
    return encode(np.tile(pool,(4,1)),np.repeat(np.arange(4),len(pool)))


def batches(pool,seed,n,old):
    rng = np.random.default_rng(seed)
    for _ in range(n):
        x = pool[rng.integers(len(pool),size=32)]
        q = rng.integers(2,size=32)
        q[old:] += 2
        yield encode(x,q)


def scores(p,bank):
    x,y = bank
    logits = g.run(p,x)
    if not np.isfinite(logits).all():
        raise ValueError('invalid output')
    hit = (logits.argmax(1)==y).reshape(4,-1)
    return dict(old=float(hit[:2].mean()),new=float(hit[2:].mean()),
                balanced=float(hit.mean()))


def experiment(seed):
    pool,val,test = split()
    validation,held = queries(val),queries(test)
    base = g.init(seed,2)
    g.train(base,batches(pool,seed+100,g.PRE,32))
    child = g.expand(base,True)
    drift = float(np.abs(g.run(child,validation[0])-g.run(base,validation[0])).max())
    if drift != 0:
        raise ValueError('nonzero initial drift')
    record = dict(seed=seed,drift=drift,base_validation=scores(base,validation),arms=[])
    for depth,model,checks in [(2,base,PARENT_CHECKS),(3,child,CHILD_CHECKS)]:
        def stream():
            for step,batch in enumerate(batches(pool,seed+200,checks[-1],4),1):
                yield batch
                # Runs when train requests its next batch, after the Adam update.
                if step in checks:
                    row = dict(depth=depth,steps=step,macs=step*32*g.cost(depth),
                               validation=scores(model,validation))
                    if step in (CHILD,MATCH,LONG):
                        row['test'] = scores(model,held)
                    record['arms'].append(row)
        g.train(model,stream())
    return record


if __name__=='__main__':
    with ProcessPoolExecutor(max_workers=4) as workers:
        runs = list(workers.map(experiment,g.SEEDS))
    print(json.dumps(dict(numpy=np.__version__,runs=runs),indent=2,allow_nan=False))
