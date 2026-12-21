"""Check the realized budgets and independently aggregate saved predictions."""
import csv
import math
from collections import defaultdict
from train23 import ROOT, EARLY, FULL, schedule, base, ev


def read(name):
    with (ROOT / name).open() as f:
        return list(csv.DictReader(f))


def verify():
    batches = base.stream('once').split(base.BATCH)
    expected = []
    targets = updates = 0
    for i, (batch, ticks) in enumerate(zip(batches, schedule(len(batches)), strict=True), 1):
        n = int((batch[:, 1:] != -100).sum())
        targets += n
        updates += ticks*n
        expected.append((i, ticks, targets, updates))
    assert targets == FULL
    for kind in ev.KINDS:
        rows = read(f'{kind}.csv')
        assert all(math.isfinite(float(r['loss'])) for r in rows)
        assert [tuple(int(r[k]) for k in ('step','ticks','targets','updates')) for r in rows] == expected
    print('targets', targets, 'updates', updates)
    groups = defaultdict(dict)
    for r in read('fragments.csv'):
        key = r['kind'], int(r['targets']), r['mode']
        idx = int(r['book']), int(r['fragment'])
        assert idx not in groups[key]
        groups[key][idx] = [float(r[k]) for k in ('known','correct','han','hits','bits')]
    pooled = read('pooled.csv')
    assert len(groups) == len(pooled) == 16
    for r in pooled:
        group = groups.pop((r['kind'], int(r['targets']), r['mode']))
        assert set(group) == {(b,j) for b in base.s19.TEST for j in range(128)}
        known, correct, han, hits, bits = map(sum, zip(*group.values()))
        assert han == 12955 and hits == int(r['hits'])
        for k, x in zip(('known_pct','han_pct','bpc'), (100*correct/known,100*hits/han,bits/known)):
            assert abs(float(r[k])-x) < 0.00000051
    print('16 evaluations verified')


if __name__ == '__main__':
    verify()
