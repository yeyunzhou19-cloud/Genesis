"""Reconcile independent prediction counts, depth summaries and fragment scores."""
import csv
from collections import defaultdict
from math import isclose
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read(name):
    with (ROOT / name).open() as f:
        yield from csv.DictReader(f)


def check(seed):
    groups = defaultdict(dict)
    for r in read(f'depth-fragments-{seed}.csv'):
        assert int(r['seed']) == seed
        key = (r['kind'], r['mode'], r['ticks'])
        index = (r['book'], int(r['fragment']))
        assert index not in groups[key]
        groups[key][index] = tuple(float(r[k]) for k in ('known', 'correct', 'han', 'hits', 'bits'))
    indices = {(b, j) for b in ('25124', '25248') for j in range(128)}
    assert len(groups) == 12 and all(set(g) == indices for g in groups.values())
    predictions = list(read(f'predictions-{seed}.csv'))
    assert len(predictions) == 12
    for r in predictions:
        g = groups[r['kind'], r['mode'], r['ticks']]
        total = sum(a[2] for a in g.values())
        assert total == int(r['total']) == sum(int(r[k]) for k in ('han', 'unknown', 'other'))
        assert int(r['hits']) == sum(a[3] for a in g.values())
    summary = list(read(f'depth-{seed}.csv'))
    assert len(summary) == 72
    for r in summary:
        for label, n in (('one', '1'), ('deeper', r['ticks'])):
            g = groups[r['kind'], r['mode'], n]
            selected = [v for (book, j), v in g.items() if r['book'] in (book, 'pooled')]
            known, correct, han, hits, bits = map(sum, zip(*selected))
            value = {'known_pct': 100*correct/known, 'han_pct': 100*hits/han,
                     'bpc': bits/known}[r['metric']]
            assert isclose(value, float(r[label]), abs_tol=0.00000051)
        assert float(r['low']) <= float(r['delta']) <= float(r['high'])
    print(seed, 'verified')


if __name__ == '__main__':
    for seed in (42, 43):
        check(seed)
