"""Compare fixed depths and within-fragment switching on the same weights."""
import csv
import sys
import time
from statistics import median
import numpy as np
from train23 import ROOT, RUNS, EARLY, FULL, base, s, torch, ev, forward
import archive

MODES = ('one', 'two', 'alt12', 'alt21')
PAIRS = [('two', 'one'), ('one', 'single'), ('two', 'double'),
         ('one', 'shorten'), ('two', 'extend'), ('alt12', 'one'), ('alt21', 'one')]


def load(kind, targets):
    model = s.model(kind).eval()
    model.load_state_dict(torch.load(RUNS / f'{kind}-{targets}.pt', weights_only=True))
    return model


def variable(model, x, lengths):
    """Insert a blank after selected inputs and read at each character's last tick."""
    if len(lengths) != x.size(1) or not set(lengths) <= {1, 2}:
        raise ValueError(lengths)
    end = torch.tensor(lengths).cumsum(0)
    starts = end - torch.tensor(lengths)
    emb = model.emb(x)
    seq = emb.new_zeros((len(x), sum(lengths), emb.size(2)))
    seq[:, starts] = emb
    if isinstance(model, s.Single):
        state = tuple(v.expand(len(x), *v.shape[1:]) for v in model.cell.initialize_state())
        out = []
        for token in seq.unbind(1):
            y, state = model.cell(token, state)
            out.append(y)
        hidden = torch.stack(out, 1)
    else:
        hidden = model.core(seq)[0]
    return model.head(hidden[:, end-1])


def predict(model, x, mode):
    if mode in ('one', 'two'):
        return forward(model, x, 1 if mode == 'one' else 2)
    pattern = {'alt12': (1, 2), 'alt21': (2, 1)}[mode]
    return variable(model, x, [pattern[i % 2] for i in range(x.size(1))])


def controls(kind):
    groups = {}
    with (ROOT.parent / 's22' / 'fragments.csv').open() as f:
        for row in csv.DictReader(f):
            if row['kind'] != kind:
                continue
            key = int(row['book']), row['arm']
            group = groups.setdefault(key, [])
            assert int(row['fragment']) == len(group)
            group.append([float(row[k]) for k in ('known', 'correct', 'han', 'hits', 'bits')])
    return {k: np.array(v) for k, v in groups.items()}


def score():
    data = dict(ev.tests())
    fragments, pooled, paired = [], [], []
    for kind in ev.KINDS:
        groups = controls(kind)
        for targets in (EARLY, FULL):
            model = load(kind, targets)
            for mode in MODES:
                for book, batch in data.items():
                    values = list(ev.evaluate(lambda x: predict(model, x, mode), batch))
                    a = groups[book, mode] = np.array(values)
                    np.testing.assert_array_equal(a[:, [0, 2]], groups[book, 'single'][:, [0, 2]])
                    for j, (known, correct, han, hits, bits) in enumerate(values):
                        fragments.append(dict(kind=kind, targets=targets, mode=mode, book=book,
                                              fragment=j, known=known, correct=correct, han=han,
                                              hits=hits, bits=round(bits, 9)))
                sums = sum(groups[b, mode].sum(0) for b in data)
                acc, han_pct, bpc = ev.metrics(sums)
                pooled.append(dict(kind=kind, targets=targets, mode=mode, hits=int(sums[3]),
                                   known_pct=round(acc, 6), han_pct=round(han_pct, 6), bpc=round(bpc, 6)))
            pairs = PAIRS if targets == FULL else [('two','one'), ('one','early1'), ('two','early2')]
            for left, right in pairs:
                pair = {(b, key): groups[b, mode] for b in data
                        for key, mode in zip(base.MODES, (left, right))}
                for r in ev.summarize(kind, None, pair):
                    paired.append(dict(kind=kind, targets=targets, left=left, right=right,
                                       book=r['book'], metric=r['metric'], delta=r['delta'],
                                       low=r['low'], high=r['high']))
    ev.save('fragments.csv', fragments)
    ev.save('pooled.csv', pooled)
    ev.save('paired.csv', paired)


@torch.no_grad()
def benchmark():
    batches = torch.cat([batch for _, batch in ev.tests()])[:, :-1].split(16)
    rows = []
    for kind in ev.KINDS:
        model = load(kind, FULL)
        samples = {mode: [] for mode in MODES}
        for mode in MODES:
            predict(model, batches[0], mode)
        for i in range(len(MODES)):
            for mode in MODES[i:] + MODES[:i]:
                start = time.perf_counter()
                for x in batches:
                    predict(model, x, mode)
                samples[mode].append(time.perf_counter()-start)
        for mode, times in samples.items():
            rows.append(dict(kind=kind, mode=mode, threads=torch.get_num_threads(),
                             seconds=median(times), ratio=median(times)/median(samples['one']),
                             **{f'run{i}': t for i, t in enumerate(times, 1)}))
    ev.save('timing.csv', rows)


if __name__ == '__main__':
    ev.ROOT = archive.ROOT = ROOT
    archive.RUNS = RUNS
    archive.PARTS = ROOT / 'weights'
    archive.NAMES = [f'{k}-{n}.pt' for k in ev.KINDS for n in (EARLY, FULL)]
    for arg in sys.argv[1:]:
        {'score': score, 'time': benchmark, 'pack': archive.pack, 'restore': archive.restore}[arg]()
