"""Two-book retention with equal observation budgets and delayed corrections."""
import sys
import random
from collections import deque
from pathlib import Path
import numpy as np
from memory import Memory, keys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / 's24'))
import evaluate24 as old
from train24 import FULL, s, torch, ev, base, variable

BOOKS = base.s19.TEST
CAP = 8192
LAG = 192
MODES = ('off', 'shared', 'mixed', 'split', 'noisy', 'quarter', 'corrected', 'wrong')


def corpus():
    events, probes = {}, {}
    for book, doc in base.s19.read_books(base.s19.ROOT):
        tokens = s.encode(doc).tolist()
        # First 16,384 characters for learning, next 128 disjoint segments for scoring.
        rows = []
        rng = random.Random(260000+book)
        for i in range(2, 16384):
            prefix = tokens[max(0,i-5):i]
            value = tokens[i]
            if not value or not any(keys(prefix)):
                continue
            altered = 1 + (value-1+rng.randrange(1,s.V-1)) % (s.V-1) if rng.random()<.2 else value
            rows.append((prefix, value, altered))
            if len(rows) == CAP:
                break
        assert len(rows) == CAP
        events[book] = rows
        probes[book] = torch.tensor(tokens[16384:16384+128*65]).reshape(128,65)
    return events, probes


def ingest(mem, events, mode):
    pending = deque()

    def resolve():
        _, ticket, true = pending.popleft()
        if not mem.confirm(ticket, true):
            raise RuntimeError('Expired or duplicate audit')

    for i, (prefix, true, noisy) in enumerate(events):
        ticket = mem.write(prefix, noisy if mode in ('noisy','quarter','corrected') else true)
        if pending and pending[0][0] <= i:
            resolve()
        if mode == 'corrected' or (mode == 'quarter' and i % 4 == 0):
            pending.append((i+LAG, ticket, true))
    while pending:
        resolve()


def reload_memory(mem):
    snapshot = mem.dump()
    recovered = Memory.restore(snapshot)
    assert recovered.dump() == snapshot
    return recovered


def stages(events, order, mode):
    shared = mode == 'shared'
    store = Memory(CAP)
    parts = {b: Memory(CAP//2) for b in order}
    for stage, book in enumerate(order, 1):
        mem = store if shared else parts[book]
        if mode != 'off':
            ingest(mem, events[book], mode)
        if shared:
            store = reload_memory(mem)
        else:
            parts[book] = reload_memory(mem)
        stores = {b: store for b in order} if shared else parts
        used = len(store.rows) if shared else sum(len(m.rows) for m in parts.values())
        if mode == 'mixed':
            # Identical retained observations as split, but remove the book label on read.
            merged = Memory(CAP)
            for part in parts.values():
                for prefix, value, _ in part.rows.values():
                    merged.write(prefix, value)
            stores = {b: merged for b in order}
            assert len(merged.rows) == used
        yield stage, stores, used


@torch.no_grad()
def predict(kind, probes):
    model = old.load(kind, FULL, 's24')
    result = {}
    for book, batch in probes.items():
        ticks = old.steps('alt12', book, len(batch))
        result[book] = torch.cat([variable(model,b[:,:-1],n).softmax(-1)
                                  for b,n in zip(batch.split(16),ticks.split(16))])
    return result


def lookup(mem, batch, wrong):
    rows, cols, weights = [], [], []
    for j, seq in enumerate(batch.tolist()):
        for i in range(1,65):
            counts = mem.read(seq[max(0,i-5):i])
            total = sum(counts.values())
            for c, n in counts.items():
                rows.append(j*64+i-1)
                cols.append(1+c%(s.V-1) if wrong else c)
                weights.append(n/total)
    return torch.tensor(rows,dtype=torch.long), torch.tensor(cols,dtype=torch.long), torch.tensor(weights)


def measure(probs, batch, cache):
    han = torch.tensor([len(c)==1 and '一'<=c<='鿿' for c in s.vocab])
    rows, cols, weights = cache
    matched = torch.zeros(len(batch)*64,dtype=torch.bool)
    matched[rows] = True
    results = []
    for j, b in enumerate(batch.split(16)):
        start = j*1024
        p = probs[j*16:j*16+16].reshape(-1,s.V).clone()
        hit = matched[start:start+len(p)]
        mask = (rows>=start) & (rows<start+len(p))
        p[hit] *= .65
        p[rows[mask]-start,cols[mask]] += .35*weights[mask]
        torch.testing.assert_close(p.sum(1),torch.ones(len(p)),atol=1e-5,rtol=1e-5)
        y = b[:,1:]
        known = y!=0
        ishan = han[y]
        correct = p.argmax(1).reshape_as(y)==y
        bits = -p.gather(1,y.reshape(-1,1)).reshape_as(y).double().log2()
        results.extend(zip(*(a.sum(1).tolist() for a in
            (known,correct & known,ishan,correct & ishan,bits*known,hit.reshape_as(y)&known))))
    return np.array(results)


def run():
    events, probes = corpus()
    ev.ROOT = ROOT
    fragments, summary, paired, pooled = [], [], [], []
    for kind in ev.KINDS:
        probs = predict(kind, probes)
        for order in (BOOKS, BOOKS[::-1]):
            results = {}
            for mode in MODES:
                for stage, stores, used in stages(events, order, mode):
                    assert used <= CAP
                    for book in order[:stage]:
                        cache = lookup(stores[book], probes[book], mode=='wrong')
                        a = measure(probs[book], probes[book], cache)
                        results[stage,mode,book] = a
                        label = dict(kind=kind, first=order[0], stage=stage, book=book, mode=mode)
                        for j,(n,c,h,k,b,m) in enumerate(a):
                            fragments.append(dict(**label,fragment=j,known=int(n),correct=int(c),
                                                  han=int(h),hits=int(k),bits=round(b,9),matched=int(m)))
                        n,c,h,k,b,m = a.sum(0)
                        summary.append(dict(**label,stored=used,coverage=round(100*m/n,6),
                                            known_pct=round(100*c/n,6),han_pct=round(100*k/h,6),
                                            bpc=round(b/n,6)))
            for mode in MODES:
                n,c,h,k,b,m = sum(results[2,mode,book].sum(0) for book in order)
                pooled.append(dict(kind=kind,first=order[0],mode=mode,han=int(h),hits=int(k),
                                   han_pct=round(100*k/h,6),known_pct=round(100*c/n,6),bpc=round(b/n,6)))
            for book in order:
                for stage in (1,2):
                    if (stage,'corrected',book) in results:
                        np.testing.assert_array_equal(results[stage,'corrected',book],results[stage,'split',book])
            np.testing.assert_array_equal(results[1,'split',order[0]],results[2,'split',order[0]])
            pairs = [('split','off'),('shared','off'),('corrected','noisy'),('quarter','noisy'),('split','mixed'),('split','shared'),('split','wrong')]
            for left,right in pairs:
                g = {(b,key): results[2,m,b][:,:5] for b in order
                     for key,m in zip(base.MODES,(left,right))}
                for r in ev.summarize(kind,None,g):
                    paired.append(dict(kind=kind,first=order[0],left=left,right=right,book=r['book'],
                                       metric=r['metric'],delta=r['delta'],low=r['low'],high=r['high']))
            print(kind,order,flush=True)
        del probs
    ev.save('fragments.csv',fragments)
    ev.save('summary.csv',summary)
    ev.save('paired.csv',paired)
    ev.save('pooled.csv',pooled)


if __name__=='__main__':
    run()
