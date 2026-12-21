"""Evaluate all saved weights and estimate within-book paired differences."""
import csv
import math
import numpy as np
from train20 import ROOT, RUNS, MODES, POINTS, s19, s, torch, F

KINDS = ('ctm', 'gru')


def tests():
    for book, doc in s19.read_books(s19.ROOT):
        starts = (len(doc)*i//129 for i in range(1, 129))
        yield book, torch.stack([s.encode(doc[i:i+s.L+1]) for i in starts])


@torch.no_grad()
def evaluate(model, data):
    is_han = torch.tensor([len(c) == 1 and '一' <= c <= '鿿' for c in s.vocab])
    for batch in data.split(16):
        logits = model(batch[:, :-1])
        y = batch[:, 1:]
        known = y != 0
        han = is_han[y]
        hits = logits.argmax(-1) == y
        bits = F.cross_entropy(logits.transpose(1, 2), y, reduction='none',
                               ignore_index=0).double() / math.log(2)
        assert torch.isfinite(bits).all()
        for values in zip(*(a.sum(1).tolist() for a in (known, hits & known, han, hits & han, bits))):
            yield values


def metrics(a):
    known, correct, han, hits, bits = a.T
    return np.array([100*correct/known, 100*hits/han, bits/known])


def summarize(kind, blocks, groups):
    rng = np.random.default_rng(20)
    books = {}
    for book in s19.TEST:
        draws = rng.integers(128, size=(10000, 128))
        pair = []
        for mode in MODES:
            a = groups[book, mode]
            assert a.shape == (128, 5)
            pair.append(np.vstack([a.sum(0), a[draws].sum(1)]))
        books[book] = np.array(pair)
    books['pooled'] = sum(books.values())
    for book, (once, repeat) in books.items():
        for name, x, y in zip(('known_pct', 'han_pct', 'bpc'), metrics(once), metrics(repeat)):
            lo, hi = np.quantile(x[1:]-y[1:], [.025, .975])
            yield dict(kind=kind, blocks=blocks, book=book, metric=name,
                       once=round(x[0], 6), replacement=round(y[0], 6),
                       delta=round(x[0]-y[0], 6), low=round(lo, 6), high=round(hi, 6))


def save(name, rows):
    with (ROOT / name).open('w', newline='') as f:
        out = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
        out.writeheader()
        out.writerows(rows)


def run():
    with (s19.ROOT / 'fragments.csv').open() as f:
        ref = {(int(r['book']), int(r['fragment'])): (int(r['known']), int(r['han']))
               for r in csv.DictReader(f)}
    data = dict(tests())
    fragments, summary = [], []
    for kind in KINDS:
        model = s.model(kind).eval()
        for blocks in POINTS:
            groups = {}
            for mode in MODES:
                path = RUNS / f'{kind}-{mode}-{blocks}.pt'
                model.load_state_dict(torch.load(path, weights_only=True))
                for book, batch in data.items():
                    rows = list(evaluate(model, batch))
                    groups[book, mode] = np.array(rows)
                    for j, (known, correct, han, hits, bits) in enumerate(rows):
                        assert ref[book, j] == (known, han)
                        fragments.append(dict(kind=kind, blocks=blocks, book=book,
                                              mode=mode, fragment=j, known=known,
                                              correct=correct, han=han, hits=hits, bits=round(bits, 9)))
            summary.extend(summarize(kind, blocks, groups))
    save('fragments.csv', fragments)
    save('summary.csv', summary)


if __name__ == '__main__':
    run()
