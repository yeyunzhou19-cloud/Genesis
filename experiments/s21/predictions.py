"""Classify first choices at positions whose ground truth is a known Han character."""
import sys

from study21 import configure, load, forward, TICKS, ev, s, torch, MODES


@torch.no_grad()
def inspect(seed):
    rows = []
    han = torch.tensor([len(c) == 1 and '一' <= c <= '鿿' for c in s.vocab])
    data = torch.cat([batch for _, batch in ev.tests()])
    for kind in ev.KINDS:
        for mode in MODES:
            model = load(seed, kind, mode)
            for n in TICKS:
                counts = torch.zeros(len(s.vocab), dtype=torch.long)
                hits = 0
                for batch in data.split(16):
                    y = batch[:, 1:]
                    pred = forward(model, batch[:, :-1], n).argmax(-1)
                    mask = han[y]
                    counts += torch.bincount(pred[mask], minlength=len(counts))
                    hits += int(((pred == y) & mask).sum())
                top = int(counts.argmax())
                rows.append(dict(seed=seed, kind=kind, mode=mode, ticks=n,
                                 total=int(counts.sum()), hits=hits, han=int(counts[han].sum()),
                                 unknown=int(counts[0]), other=int(counts[1:][~han[1:]].sum()),
                                 top=s.vocab[top], top_count=int(counts[top])))
    ev.save(f'predictions-{seed}.csv', rows)


if __name__ == '__main__':
    configure()
    for arg in sys.argv[1:]:
        inspect(int(arg))
