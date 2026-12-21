"""Score matched and mismatched train/inference depths on S19 fragments."""
import csv
import sys
from statistics import median
import time
import numpy as np
from train22 import ROOT, RUNS, FULL, HALF, EARLY, s, ev, torch, base, forward
import archive

# labels -> (training steps per character, effective targets, inference steps)
ARMS = {
    'early1': (1, EARLY, 1), 'early2': (2, EARLY, 2),
    'single': (1, FULL, 1), 'half': (2, HALF, 2), 'double': (2, FULL, 2),
    'extend': (1, FULL, 2), 'shorten': (2, FULL, 1), 'four': (2, FULL, 4),
}
PAIRS = [('early2', 'early1'), ('half', 'single'), ('double', 'single'),
         ('double', 'extend'), ('shorten', 'double'), ('four', 'double')]


def load(kind, arm):
    ticks, targets, n = ARMS[arm]
    if ticks == 1:
        blocks = 20000 if targets == EARLY else 100625
        path = base.RUNS / f'{kind}-once-{blocks}.pt'
    else:
        path = RUNS / f'{kind}-{targets}.pt'
    model = s.model(kind).eval()
    model.load_state_dict(torch.load(path, weights_only=True))
    return lambda x: forward(model, x, n)


def references():
    for file in (base.ROOT / 'fragments.csv', ROOT.parent / 's21' / 'depth-fragments-42.csv'):
        with file.open() as f:
            for r in csv.DictReader(f):
                if r['mode'] != 'once' or r.get('ticks', '2') != '2':
                    continue
                arm = 'extend' if 'ticks' in r else ('early1' if r['blocks'] == '20000' else 'single')
                yield (r['kind'], arm, int(r['book']), int(r['fragment'])), [
                    float(r[k]) for k in ('known', 'correct', 'han', 'hits', 'bits')]


def score():
    ref = dict(references())
    data = dict(ev.tests())
    fragments, summary, pooled = [], [], []
    for kind in ev.KINDS:
        results = {}
        for arm, (train, targets, infer) in ARMS.items():
            predict = load(kind, arm)
            for book, batch in data.items():
                values = list(ev.evaluate(predict, batch))
                results[book, arm] = np.array(values)
                for j, row in enumerate(values):
                    if train == 1:
                        np.testing.assert_allclose(row, ref[kind, arm, book, j], rtol=0, atol=1e-7)
                    known, correct, han, hits, bits = row
                    fragments.append(dict(kind=kind, arm=arm, book=book, fragment=j, known=known,
                                          correct=correct, han=han, hits=hits, bits=round(bits, 9)))
            totals = sum(results[b, arm].sum(0) for b in data)
            acc, han_pct, bpc = ev.metrics(totals)
            pooled.append(dict(kind=kind, arm=arm, train=train, targets=targets,
                               updates=targets*train, infer=infer, known_pct=round(acc, 6),
                               han_pct=round(han_pct, 6), bpc=round(bpc, 6)))
        for left, right in PAIRS:
            groups = {(b, key): results[b, arm] for b in data
                      for key, arm in zip(base.MODES, (left, right))}
            for r in ev.summarize(kind, None, groups):
                summary.append(dict(kind=kind, left=left, right=right, book=r['book'],
                                    metric=r['metric'], delta=r['delta'], low=r['low'], high=r['high']))
    ev.save('fragments.csv', fragments)
    ev.save('pooled.csv', pooled)
    ev.save('paired.csv', summary)


@torch.no_grad()
def benchmark():
    batches = torch.cat([batch for _, batch in ev.tests()])[:, :-1].split(16)
    rows = []
    for kind in ev.KINDS:
        arms = ['single', 'double']
        models = {arm: load(kind, arm) for arm in arms}
        for predict in models.values():
            predict(batches[0])
        times = {arm: [] for arm in arms}
        for i in range(6):
            for arm in arms[::(-1)**i]:
                start = time.perf_counter()
                for x in batches:
                    models[arm](x)
                times[arm].append(time.perf_counter()-start)
        for arm, samples in times.items():
            rows.append(dict(kind=kind, arm=arm, threads=torch.get_num_threads(),
                             seconds=median(samples), ratio=median(samples)/median(times['single']),
                             **{f'run{i}': t for i, t in enumerate(samples, 1)}))
    ev.save('timing.csv', rows)


if __name__ == '__main__':
    ev.ROOT = archive.ROOT = ROOT
    archive.RUNS = RUNS
    archive.PARTS = ROOT / 'weights'
    archive.NAMES = [f'{k}-{n}.pt' for k in ev.KINDS for n in (EARLY, HALF, FULL)]
    for arg in sys.argv[1:]:
        {'score': score, 'time': benchmark, 'pack': archive.pack, 'restore': archive.restore}[arg]()
