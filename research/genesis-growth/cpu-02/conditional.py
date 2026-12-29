"""Depth and replay on conditional retrieval. Run next to cpu-01."""
from pathlib import Path
import importlib.util
import json

source = Path(__file__).resolve().parents[1] / 'cpu-01' / 'growth.py'
spec = importlib.util.spec_from_file_location('cpu01_local', source)
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
g.T = 7
np = g.np
COUNTS = (0, 4, 8, 16)
STEPS = 400
LONG = round(STEPS*g.cost(3)/g.cost(2))


def split():
    pool = np.indices((8,)*6, dtype=np.int16).reshape(6,-1).T
    np.random.default_rng(8071).shuffle(pool)
    return pool[1024:], pool[:1024]


def encode(seq,q):
    i = np.arange(len(seq))
    # For q=2,3 the parity of the corresponding old result picks the source.
    index = np.where(q<2,q,2+2*(q%2)+seq[i,q%2]%2)
    return np.column_stack((seq,q+8)),seq[i,index]


def stream(pool,seed,n,k):
    rng = np.random.default_rng(seed)
    for _ in range(n):
        seq = pool[rng.integers(len(pool),size=g.B)]
        q = rng.integers(2,size=g.B)
        q[k:] += 2
        yield encode(seq,q)


def score(logits,y):
    ok = (logits.argmax(1)==y).reshape(4,-1)
    return dict(old=float(ok[:2].mean()),new=float(ok[2:].mean()),
                balanced=float(ok.mean()),by_query=ok.mean(1).tolist())


def experiment(seed,train,test):
    x,y = encode(np.tile(test,(4,1)),np.repeat(np.arange(4),len(test)))
    base = g.init(seed,2)
    g.train(base,stream(train,seed+100,g.PRE,32))
    initial = g.run(base,x)
    child = g.expand(base,True)
    drift = float(np.max(np.abs(g.run(child,x)-initial)))
    if drift != 0:
        raise ValueError('initial drift')
    rows = []
    for k in COUNTS:
        for depth,n in [(2,STEPS),(2,LONG),(3,STEPS)]:
            model = g.expand_copy(base if depth==2 else child)
            g.train(model,stream(train,seed+200,n,k))
            rows.append(dict(depth=depth,steps=n,replay=k/32,macs=n*32*g.cost(depth),
                             **score(g.run(model,x),y)))
    return dict(seed=seed,base=score(initial,y),drift=drift,arms=rows)


if __name__ == '__main__':
    train,test = split()
    rows = [experiment(s,train,test) for s in g.SEEDS]
    print(json.dumps(dict(numpy=np.__version__,runs=rows),indent=2,allow_nan=False))
