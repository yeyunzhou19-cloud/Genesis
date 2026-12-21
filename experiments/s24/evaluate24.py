"""Pair S23 and S24 on identical fixed, alternating and randomly switched schedules."""
import csv
import sys
import time
from statistics import median
import numpy as np
from train24 import ROOT, RUNS, BUDGET, FULL, s, torch, ev, base, prev, variable, schedule
import archive

MODES = (*prev.MODES, 'random')


def load(kind, targets, source):
    folder = {'s23': prev.RUNS, 's24': RUNS}[source]
    model = s.model(kind).eval()
    model.load_state_dict(torch.load(folder / f'{kind}-{targets}.pt', weights_only=True))
    return model


def steps(mode, book, size):
    if mode == 'random':
        g = torch.Generator().manual_seed(240000+book)
        return schedule(torch.full((size,), s.L), size*s.L//2, g)
    pattern = {'one': [1], 'two': [2], 'alt12': [1, 2], 'alt21': [2, 1]}[mode]
    return torch.tensor(pattern).repeat(size, s.L//len(pattern))


def measure(model, batch, ticks):
    rows = []
    for b, n in zip(batch.split(16), ticks.split(16), strict=True):
        rows.extend(ev.evaluate(lambda x: variable(model, x, n), b))
    return np.array(rows)


def reference():
    with (prev.ROOT/'fragments.csv').open() as f:
        return {(r['kind'], int(r['targets']), r['mode'], int(r['book']), int(r['fragment'])):
                [float(r[k]) for k in ('known', 'correct', 'han', 'hits', 'bits')]
                for r in csv.DictReader(f)}


def score():
    ref = reference()
    data = dict(ev.tests())
    fragments, pooled, contrasts = [], [], []
    for kind in ev.KINDS:
        for targets in BUDGET:
            groups = {}
            for source in ('s23', 's24'):
                model = load(kind, targets, source)
                for mode in MODES:
                    for book, batch in data.items():
                        values = measure(model, batch, steps(mode, book, len(batch)))
                        groups[source, mode, book] = values
                        for j, (known, correct, han, hits, bits) in enumerate(values):
                            if source == 's23' and mode in prev.MODES:
                                expected = ref[kind, targets, mode, book, j]
                                np.testing.assert_array_equal(values[j, :4], expected[:4])
                                np.testing.assert_allclose(bits, expected[-1], rtol=0, atol=1e-4)
                            fragments.append(dict(kind=kind, targets=targets, source=source, mode=mode,
                                                  book=book, fragment=j, known=int(known), correct=int(correct),
                                                  han=int(han), hits=int(hits), bits=round(bits, 9)))
                    totals = sum(groups[source, mode, b].sum(0) for b in data)
                    acc, han_pct, bpc = ev.metrics(totals)
                    pooled.append(dict(kind=kind, targets=targets, source=source, mode=mode,
                                       hits=int(totals[3]), known_pct=round(acc, 6),
                                       han_pct=round(han_pct, 6), bpc=round(bpc, 6)))
            pairs = [(('s24', m), ('s23', m)) for m in MODES]
            pairs += [(('s24', m), ('s24', 'one')) for m in MODES[1:]]
            for left, right in pairs:
                pair = {(b, key): groups[src, m, b] for b in data
                        for key, (src, m) in zip(base.MODES, (left, right))}
                for r in ev.summarize(kind, None, pair):
                    contrasts.append(dict(kind=kind, targets=targets, left='-'.join(left),
                                          right='-'.join(right), book=r['book'], metric=r['metric'],
                                          delta=r['delta'], low=r['low'], high=r['high']))
    ev.save('fragments.csv', fragments)
    ev.save('pooled.csv', pooled)
    ev.save('paired.csv', contrasts)


@torch.no_grad()
def benchmark():
    data = dict(ev.tests())
    batches = torch.cat(list(data.values()))[:, :-1].split(16)
    patterns = {m: torch.cat([steps(m, b, len(x)) for b,x in data.items()]).split(16) for m in MODES}
    rows = []
    for kind in ev.KINDS:
        model = load(kind, FULL, 's24')
        times = {m: [] for m in MODES}
        for m in MODES:
            variable(model, batches[0], patterns[m][0])
        for i in range(len(MODES)):
            for mode in MODES[i:] + MODES[:i]:
                start = time.perf_counter()
                for x, n in zip(batches, patterns[mode], strict=True):
                    variable(model, x, n)
                times[mode].append(time.perf_counter()-start)
        for mode, t in times.items():
            rows.append(dict(kind=kind, mode=mode, threads=torch.get_num_threads(),
                             seconds=median(t), ratio=median(t)/median(times['one']),
                             **{f'run{i}': v for i, v in enumerate(t, 1)}))
    ev.save('timing.csv', rows)


if __name__ == '__main__':
    ev.ROOT = archive.ROOT = ROOT
    archive.RUNS = RUNS
    archive.PARTS = ROOT / 'weights'
    archive.NAMES = [f'{k}-{n}.pt' for k in ev.KINDS for n in BUDGET]
    for arg in sys.argv[1:]:
        {'score': score, 'time': benchmark, 'pack': archive.pack, 'restore': archive.restore}[arg]()
