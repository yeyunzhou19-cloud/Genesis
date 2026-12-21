"""Rebuild both training traces and check the reported totals."""
import csv
import hashlib
import math
from collections import defaultdict
from train24 import ROOT, BUDGET, base, ev, prev, plan


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def verify():
    data = base.stream('once')
    ticks = plan(data)
    assert ((ticks > 0) == (data[:, 1:] != -100)).all()
    assert int(ticks.max()) == 2
    expected = []
    digest = hashlib.sha256()
    targets = updates = 0
    for step, n in enumerate(ticks.split(base.BATCH), 1):
        targets += int((n > 0).sum())
        updates += int(n.sum())
        digest.update(n.byte().numpy().tobytes())
        expected.append((step, targets, updates, digest.hexdigest()))
    for kind in ev.KINDS:
        rows = read(ROOT / f'{kind}.csv')
        assert all(math.isfinite(float(r['loss'])) for r in rows)
        assert [(int(r['step']), int(r['targets']), int(r['updates']), r['digest'])
                for r in rows] == expected
        for folder in (ROOT, prev.ROOT):
            checkpoints = {int(r['targets']): int(r['updates']) for r in read(folder / f'{kind}.csv')
                           if int(r['targets']) in BUDGET}
            assert checkpoints == BUDGET
    print('Matched S23 budgets:', BUDGET)
    groups = defaultdict(dict)
    for r in read(ROOT / 'fragments.csv'):
        key = (r['kind'], int(r['targets']), r['source'], r['mode'])
        idx = int(r['book']), int(r['fragment'])
        assert idx not in groups[key]
        groups[key][idx] = [float(r[k]) for k in ('known','correct','han','hits','bits')]
    pooled = read(ROOT / 'pooled.csv')
    assert len(groups) == len(pooled) == 40
    for r in pooled:
        g = groups.pop((r['kind'], int(r['targets']), r['source'], r['mode']))
        assert set(g) == {(b,j) for b in base.s19.TEST for j in range(128)}
        known, correct, han, hits, bits = map(sum, zip(*g.values()))
        assert han == 12955 and hits == int(r['hits'])
        for k, x in zip(('known_pct','han_pct','bpc'), (100*correct/known,100*hits/han,bits/known)):
            assert abs(float(r[k])-x) < 0.00000051
    print('40 evaluations verified')


if __name__ == '__main__':
    verify()
