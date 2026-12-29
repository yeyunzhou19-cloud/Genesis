"""Small CPU depth-growth experiment. No downloads or external model weights."""
import os
for name in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS'):
    os.environ[name] = '1'
import json
import numpy as np

D, V, T, B = 16, 8, 5, 32
PRE, STEPS = 300, 180
SEEDS = (17, 29, 43, 59, 71)


def init(seed, depth):
    rng = np.random.default_rng(seed)
    def weight(n, m):
        return rng.normal(size=(n,m)) / np.sqrt(n)
    p = {'emb':weight(V+4,D), 'pos':weight(T,D), 'head':weight(D,V)}
    for i in range(depth):
        for k,n,m in [('qkv',D,3*D),('out',D,D),('up',D,2*D),('down',2*D,D)]:
            p[str(i)+k] = weight(n,m)
    return p


def expand(p, zero):
    new = {k:v.copy() for k,v in p.items()}
    for key in ('qkv','out','up','down'):
        new['2'+key] = p['1'+key].copy()
        if zero and key in ('out','down'):
            new['2'+key].fill(0)
    return new


def softmax(x):
    e = np.exp(x-x.max(-1,keepdims=True))
    return e/e.sum(-1,keepdims=True)


def transpose(x):
    return x.swapaxes(-2,-1)


def grad_weight(x,y):
    return x.reshape(-1,x.shape[-1]).T @ y.reshape(-1,y.shape[-1])


def run(p, inputs, labels=None):
    x = p['emb'][inputs]+p['pos']
    cache = []
    mask = np.triu(np.full((T,T),-np.inf),1)
    for j in range((len(p)-3)//4):
        i = str(j)
        q,k,v = np.split(x @ p[i+'qkv'],3,axis=2)
        a = softmax(q @ transpose(k)/np.sqrt(D)+mask)
        z = a @ v
        h = x + z @ p[i+'out']
        f = np.tanh(h @ p[i+'up'])
        cache.append((i,x,q,k,v,a,z,h,f))
        x = h + f @ p[i+'down']
    logits = x[:,-1] @ p['head']
    if labels is None:
        return logits
    prob = softmax(logits)
    idx = np.arange(len(labels))
    loss = -np.log(prob[idx,labels]).mean()
    prob[idx,labels] -= 1
    prob /= len(labels)
    g = {'head':x[:,-1].T @ prob}
    dx = np.zeros_like(x)
    dx[:,-1] = prob @ p['head'].T
    for i,x,q,k,v,a,z,h,f in reversed(cache):
        g[i+'down'] = grad_weight(f,dx)
        df = (dx @ p[i+'down'].T)*(1-f*f)
        g[i+'up'] = grad_weight(h,df)
        dh = dx + df @ p[i+'up'].T
        g[i+'out'] = grad_weight(z,dh)
        dz = dh @ p[i+'out'].T
        da = dz @ transpose(v)
        ds = a*(da-(da*a).sum(-1,keepdims=True))/np.sqrt(D)
        dqkv = np.concatenate((ds @ k, transpose(ds) @ q, transpose(a) @ dz),axis=2)
        g[i+'qkv'] = grad_weight(x,dqkv)
        dx = dh + dqkv @ p[i+'qkv'].T
    g['pos'] = dx.sum(0)
    g['emb'] = np.zeros_like(p['emb'])
    np.add.at(g['emb'],inputs,dx)
    return loss,g


def batches(digits,seed,n,old_count):
    rng = np.random.default_rng(seed)
    for _ in range(n):
        seq = digits[rng.integers(len(digits),size=B)]
        query = rng.integers(2,size=B)
        query[old_count:] += 2
        yield np.column_stack((seq,V+query)),seq[np.arange(B),query]


def train(p,stream,probe=None):
    m = {k:np.zeros_like(v) for k,v in p.items()}
    s = {k:np.zeros_like(v) for k,v in p.items()}
    for t,(x,y) in enumerate(stream,1):
        loss,g = run(p,x,y)
        if not np.isfinite(loss):
            raise ValueError('nonfinite loss')
        for k in p:
            m[k] = .9*m[k]+.1*g[k]
            s[k] = .999*s[k]+.001*g[k]**2
            p[k] -= .003*(m[k]/(1-.9**t))/(np.sqrt(s[k]/(1-.999**t))+1e-8)
        if probe is not None and t == 45:
            probe()


def measure(logits,test):
    ok = (logits.argmax(1)==test.T.reshape(-1)).reshape(4,-1)
    return [float(ok[:2].mean()),float(ok[2:].mean())]


def cost(depth):
    # Dense matrix MACs per sequence in forward pass, backward twice forward.
    return 3*(depth*(8*T*D*D+2*T*T*D)+D*V)


def experiment(seed):
    pool = np.indices((V,)*4).reshape(4,-1).T
    np.random.default_rng(123).shuffle(pool)
    test,training = pool[:512],pool[512:]
    queries = np.vstack([np.column_stack((test,np.full(len(test),V+j))) for j in range(4)])
    base = init(seed,2)
    train(base,batches(training,seed+100,PRE,B))
    initial = run(base,queries)
    steps2 = STEPS*cost(3)//cost(2)
    record = {'seed':seed,'base':measure(initial,test)}
    for arm,p,n,replay in [
        ('same_steps',expand_copy(base),STEPS,8),
        ('same_budget',expand_copy(base),steps2,8),
        ('copy',expand(base,False),STEPS,8),
        ('identity',expand(base,True),STEPS,8),
        ('identity_no_replay',expand(base,True),STEPS,0),
        ('matched_new_only',expand(base,True),STEPS,8),
        ('scratch',init(seed+1000,3),STEPS,8)]:
        before = run(p,queries)
        drift = float(np.max(np.abs(before-initial)))
        if arm.startswith('identity') and drift != 0:
            raise ValueError('identity failure')
        stream = batches(training,seed+200,n,replay)
        if arm == 'matched_new_only':
            stream = ((x[8:],y[8:]) for x,y in stream)
        mid = []
        train(p,stream,lambda: mid.extend(measure(run(p,queries),test)))
        record[arm] = dict(steps=n,step45=mid,macs=n*(24 if arm=="matched_new_only" else B)*cost(2 if arm.startswith('same') else 3),
                           before=measure(before,test),max_logit_delta=drift,
                           after=measure(run(p,queries),test))
    return record


def expand_copy(p):
    return {k:v.copy() for k,v in p.items()}


if __name__ == '__main__':
    rows = [experiment(seed) for seed in SEEDS]
    print(json.dumps(dict(numpy=np.__version__,params=[sum(x.size for x in init(0,d).values())
                     for d in (2,3)],runs=rows),indent=2,allow_nan=False))
