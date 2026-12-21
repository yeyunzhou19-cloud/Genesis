"""Equal-budget comparison on both S24 test books."""
import csv
import sys
import time
from statistics import median
import numpy as np
from policy import ROOT, POLICIES, CONTROLS, calibrate, run, old, s, torch, ev, FULL, base, variable

MODES = POLICIES + CONTROLS


def references():
    with (old.ROOT / 'fragments.csv').open() as f:
        return {(r['kind'], r['mode'], int(r['book']), int(r['fragment'])):
                [float(r[k]) for k in ('known','correct','han','hits','bits')]
                for r in csv.DictReader(f) if r['source']=='s24' and int(r['targets'])==FULL}


@torch.no_grad()
def score():
    ref = references()
    fragments, pooled, paired = [], [], []
    data = dict(ev.tests())
    for kind in ev.KINDS:
        model = old.load(kind, FULL, 's24')
        tables = calibrate(model)
        groups = {}
        for mode in MODES:
            forced = 0
            for book, batch in data.items():
                fixed = old.steps(mode, book, len(batch)) if mode in CONTROLS else None
                values = []
                for j, b in enumerate(batch.split(16)):
                    x = b[:, :-1]
                    logits, ticks, _ = run(model, x, mode, tables.get(mode),
                                           fixed[j*16:j*16+16] if fixed is not None else None)
                    assert (ticks.sum(1) == 96).all()
                    # Replay every decision through the independent S24 vectorized path.
                    replay = variable(model, x, ticks)
                    torch.testing.assert_close(logits, replay, rtol=1e-4, atol=1e-4)
                    assert torch.equal(logits.argmax(-1), replay.argmax(-1))
                    rows = list(ev.evaluate(lambda _: logits, b))
                    for local, row in enumerate(rows):
                        i = j*16 + local
                        if mode in CONTROLS:
                            expected = ref[kind, mode, book, i]
                            np.testing.assert_array_equal(row[:4], expected[:4])
                            assert abs(row[4]-expected[4]) < .001
                        actions = ''.join(map(str, ticks[local].tolist()))
                        tail = 64-len(actions.rstrip(actions[-1]))
                        forced += tail
                        known, correct, han, hits, bits = row
                        fragments.append(dict(kind=kind, mode=mode, book=book, fragment=i,
                                              known=known, correct=correct, han=han, hits=hits,
                                              bits=round(bits,9), actions=actions))
                    values.extend(rows)
                groups[book, mode] = np.array(values)
            totals = sum(groups[b, mode].sum(0) for b in data)
            acc, han, bpc = ev.metrics(totals)
            pooled.append(dict(kind=kind, mode=mode, hits=int(totals[3]), known_pct=round(acc,6),
                               han_pct=round(han,6), bpc=round(bpc,6), mean_final_run=forced/256))
            print(pooled[-1], flush=True)
        for policy in POLICIES:
            for control in CONTROLS:
                pair = {(b, key): groups[b, mode] for b in data
                        for key, mode in zip(base.MODES, (policy, control))}
                for r in ev.summarize(kind, None, pair):
                    paired.append(dict(kind=kind, policy=policy, control=control, book=r['book'],
                                       metric=r['metric'], delta=r['delta'], low=r['low'], high=r['high']))
    ev.save('fragments.csv', fragments)
    ev.save('pooled.csv', pooled)
    ev.save('paired.csv', paired)


def benchmark():
    rows = []
    data = dict(ev.tests())
    batches = torch.cat(list(data.values()))[:, :-1].split(16)
    fixed = {m: torch.cat([old.steps(m,b,len(x)) for b,x in data.items()]).split(16)
             for m in CONTROLS}
    for kind in ev.KINDS:
        model = old.load(kind, FULL, 's24')
        tables = calibrate(model)
        times = {m: [] for m in MODES}
        def predict(mode, i):
            return run(model, batches[i], mode, tables.get(mode),
                       fixed[mode][i] if mode in fixed else None)
        for m in MODES:
            predict(m, 0)
        for i in range(len(MODES)):
            for mode in MODES[i:] + MODES[:i]:
                start = time.perf_counter()
                for j in range(len(batches)):
                    predict(mode, j)
                times[mode].append(time.perf_counter()-start)
        for mode, t in times.items():
            rows.append(dict(kind=kind, mode=mode, threads=torch.get_num_threads(),
                             seconds=median(t), ratio=median(t)/median(times['random']),
                             **{f'run{i}': v for i,v in enumerate(t,1)}))
    ev.save('timing.csv', rows)


if __name__ == '__main__':
    ev.ROOT = ROOT
    for cmd in sys.argv[1:]:
        {'score': score, 'time': benchmark}[cmd]()
