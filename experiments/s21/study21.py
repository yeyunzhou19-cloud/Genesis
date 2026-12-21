"""Reuse S20 archives and evaluation without overwriting the S20 results."""
import csv
import numpy as np
import sys
import time
from statistics import median

from replica import ROOT, RUNS, SEED, base
import archive
import evaluate as ev
from train20 import s, torch, MODES, POINTS

TICKS = (1, 2, 4)
FINAL = POINTS[-1]


def configure():
    ev.ROOT = archive.ROOT = ROOT
    ev.RUNS = archive.RUNS = RUNS
    archive.PARTS = ROOT / 'weights'


def load(seed, kind, mode):
    folder = {42: base.RUNS, SEED: RUNS}[seed]
    model = s.model(kind).eval()
    state = torch.load(folder / f'{kind}-{mode}-{FINAL}.pt', weights_only=True)
    model.load_state_dict(state)
    return model


def forward(model, x, ticks):
    if ticks not in TICKS:
        raise ValueError(ticks)
    if isinstance(model, s.Single):
        return s.depth.Model.forward(model, x, ticks)
    # Each GRU input embedding is followed by ticks-1 zero vectors.
    emb = model.emb(x)
    if ticks > 1:
        padded = emb.new_zeros((len(x), x.size(1)*ticks, emb.size(-1)))
        padded[:, ::ticks] = emb
        emb = padded
    outputs, _ = model.core(emb)
    return model.head(outputs[:, ticks-1::ticks])


def baseline(seed):
    folder = base.ROOT if seed == 42 else ROOT
    with (folder / 'fragments.csv').open() as f:
        return {(r['kind'], r['mode'], int(r['book']), int(r['fragment'])):
                tuple(float(r[k]) for k in ('known', 'correct', 'han', 'hits', 'bits'))
                for r in csv.DictReader(f) if int(r['blocks']) == FINAL}


def depth(seed):
    ref = baseline(seed)
    data = dict(ev.tests())
    rows, summaries = [], []
    for kind in ev.KINDS:
        for mode in MODES:
            model = load(seed, kind, mode)
            scores = {}
            for ticks in TICKS:
                for book, batch in data.items():
                    values = list(ev.evaluate(lambda x: forward(model, x, ticks), batch))
                    scores[book, ticks] = np.array(values)
                    for j, vals in enumerate(values):
                        known, correct, han, hits, bits = vals
                        expected = ref[kind, mode, book, j]
                        if ticks == 1:
                            np.testing.assert_allclose(vals, expected, rtol=0, atol=1e-7)
                        rows.append(dict(seed=seed, kind=kind, mode=mode, ticks=ticks,
                                         book=book, fragment=j, known=known, correct=correct,
                                         han=han, hits=hits, bits=round(bits, 9)))
            for ticks in TICKS[1:]:
                # S20 computes first arm minus second arm, here deeper minus one step.
                groups = {(book, arm): scores[book, n] for book in data
                          for arm, n in zip(MODES, (ticks, 1))}
                for r in ev.summarize(kind, FINAL, groups):
                    summaries.append(dict(seed=seed, kind=kind, mode=mode, ticks=ticks,
                                          book=r['book'], metric=r['metric'], one=r['replacement'],
                                          deeper=r['once'], delta=r['delta'], low=r['low'], high=r['high']))
    ev.save(f'depth-fragments-{seed}.csv', rows)
    ev.save(f'depth-{seed}.csv', summaries)


@torch.no_grad()
def benchmark():
    batches = torch.cat([batch[:, :-1] for _, batch in ev.tests()]).split(16)
    results = []
    for kind in ev.KINDS:
        model = load(SEED, kind, 'once')
        samples = {n: [] for n in TICKS}
        for n in TICKS:
            forward(model, batches[0], n)
        for i in range(3):
            for n in TICKS[i:] + TICKS[:i]:
                start = time.perf_counter()
                for batch in batches:
                    forward(model, batch, n)
                samples[n].append(time.perf_counter()-start)
        for n, times in samples.items():
            results.append(dict(kind=kind, ticks=n, threads=torch.get_num_threads(),
                                targets=sum(b.numel() for b in batches),
                                seconds1=times[0], seconds2=times[1], seconds3=times[2],
                                median_seconds=median(times), ratio=median(times)/median(samples[1])))
    ev.save('timing.csv', results)


if __name__ == '__main__':
    configure()
    commands = {'pack': archive.pack, 'restore': archive.restore, 'evaluate': ev.run,
                'depth42': lambda: depth(42), 'depth43': lambda: depth(SEED),
                'time': benchmark}
    for arg in sys.argv[1:]:
        commands[arg]()
