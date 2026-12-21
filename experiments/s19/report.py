"""Paired fragment bootstrap, resampling separately within each book."""
import csv
import numpy as np
from study import ROOT, TEST, write

groups = {}
with (ROOT / 'fragments.csv').open() as f:
    for row in csv.DictReader(f):
        key = (int(row['blocks']), int(row['book']), row['mode'])
        groups.setdefault(key, []).append(row)
assert len(groups) == 8


def metrics(a):
    known, correct, han, hits, bits = a.T
    return np.array([100*correct/known, 100*hits/han, bits/known])


rng = np.random.default_rng(19)
summary = []
for blocks in (20000, 100625):
    totals = []
    for book in TEST:
        draws = rng.integers(128, size=(10000, 128))
        pair = []
        for mode in ('once', 'replacement'):
            rows = groups[blocks, book, mode]
            assert [int(r['fragment']) for r in rows] == list(range(128))
            a = np.array([[float(r[k]) for k in ('known','correct','han','hits','bits')] for r in rows])
            pair.append(a)
            totals.append(np.vstack([a.sum(0), a[draws].sum(1)]))
        assert np.array_equal(pair[0][:, [0, 2]], pair[1][:, [0, 2]])
    for book, ab in zip((*TEST, 'pooled'), (totals[:2], totals[2:], np.add(totals[:2], totals[2:]))):
        x, y = map(metrics, ab)
        for name, u, v in zip(('known_pct', 'han_pct', 'bpc'), x, y):
            lo, hi = np.quantile(u[1:] - v[1:], [.025, .975])
            summary.append(dict(blocks=blocks, book=book, metric=name,
                                once=round(u[0], 6), replacement=round(v[0], 6),
                                delta=round(u[0]-v[0], 6), low=round(lo, 6), high=round(hi, 6)))
write('summary.csv', summary)
