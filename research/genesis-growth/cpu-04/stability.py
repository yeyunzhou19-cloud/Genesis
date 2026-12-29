"""Controlled CPU follow-up to cpu-03. No external weights."""
import importlib.util
import itertools
import json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('cpu03',ROOT/'cpu-03/capacity.py')
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)
np,g = c.np,c.g
SEEDS = (43,59)
RATES = (.0015,.003,.006)
SPLITS = ('original','fresh1','fresh2')


def datasets():
    train,val,test = c.split()
    result = {'original':(train,val,test)}
    # Build unique disjoint sets using the original little-endian encoding.
    occupied = set(np.vstack((train,val,test)).astype(np.int64) @ (8**np.arange(8)))
    rng = np.random.default_rng(90341)
    for name in SPLITS[1:]:
        ids = []
        while len(ids)<67584:
            for i in rng.integers(8**8,size=8192):
                if i not in occupied:
                    occupied.add(i)
                    ids.append(i)
                    if len(ids)==67584:
                        break
        pool = ((np.array(ids)[:,None] >> (3*np.arange(8))) & 7).astype(np.int16)
        result[name] = pool[2048:],pool[1024:2048],pool[:1024]
    return result


def train(p,stream,lr):
    # Same Adam arithmetic as cpu-01 with a configurable step size.
    m = {k:np.zeros_like(v) for k,v in p.items()}
    s = {k:np.zeros_like(v) for k,v in p.items()}
    for t,(x,y) in enumerate(stream,1):
        loss,grad = g.run(p,x,y)
        if not np.isfinite(loss):
            raise ValueError('nonfinite loss')
        for k in p:
            m[k] = .9*m[k]+.1*grad[k]
            s[k] = .999*s[k]+.001*grad[k]**2
            p[k] -= lr*(m[k]/(1-.9**t))/(np.sqrt(s[k]/(1-.999**t))+1e-8)


def run(args):
    name,init,pre = args
    pool,val,test = datasets()[name]
    bank = c.queries(val if name=='original' else test)
    base = g.init(init,2)
    g.train(base,c.batches(pool,pre+100,300,32))
    rows = []
    for later,lr in itertools.product(SEEDS,RATES):
        p = g.expand_copy(base)
        train(p,c.batches(pool,later+200,c.MATCH,4),lr)
        rows.append(dict(split=name,init=init,pre=pre,later=later,lr=lr,**c.scores(p,bank)))
    return rows


if __name__=='__main__':
    with ProcessPoolExecutor(max_workers=6) as workers:
        blocks = workers.map(run,itertools.product(SPLITS,SEEDS,SEEDS))
        rows = list(itertools.chain.from_iterable(blocks))
    print(json.dumps(dict(numpy=np.__version__,rows=rows),indent=2,allow_nan=False))
