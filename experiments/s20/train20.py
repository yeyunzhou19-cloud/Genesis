"""S20: train S18 models on exactly the S19 streams."""
import csv
import hashlib
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT.parent / name) for name in ('s18', 's19')]
import study as s19
import study18 as s
from study18 import torch, nn, F

RUNS = ROOT / 'runs'
BATCH = 80
MODES = ('once', 'replacement')
POINTS = (20000, 100625)


def stream(mode):
    docs = {k: s.BOOKS[k] for k in s.TRAIN}
    blocks = s19.schedule(docs)[MODES.index(mode)]
    with (s19.ROOT / 'fragments.csv').open() as f:
        ref = {int(r['blocks']): r for r in csv.DictReader(f) if r['mode'] == mode}
    digest = hashlib.sha256()
    tokens = {k: s.encode(doc) for k, doc in docs.items()}
    data = torch.full((len(blocks), s.L+1), -100, dtype=torch.long)
    for i, (k, start, n) in enumerate(blocks):
        digest.update(f'{k},{start},{n}\n'.encode())
        data[i, :n+1] = tokens[k][start:start+n+1]
        if i+1 in POINTS:
            row = ref[i+1]
            assert digest.hexdigest() == row['digest']
            assert int((data[:i+1, 1:] != -100).sum()) == int(row['targets'])
    assert len(blocks) == POINTS[-1]
    return data


def fit(kind, mode):
    data = stream(mode)
    model = s.model(kind)
    opt = torch.optim.AdamW(model.parameters(), lr=.001)
    start = time.monotonic()
    for i, batch in enumerate(data.split(BATCH)):
        x, y = batch[:, :-1].clamp_min(0), batch[:, 1:]
        opt.zero_grad(set_to_none=True)
        loss = F.cross_entropy(model(x).flatten(0, 1), y.flatten(), ignore_index=-100)
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), 1, error_if_nonfinite=True)
        opt.step()
        end = i*BATCH + len(batch)
        if end in POINTS:
            torch.save(model.state_dict(), RUNS / f'{kind}-{mode}-{end}.pt')
        if i % 50 == 0 or end in POINTS:
            print(kind, mode, end, round(loss.item(), 4), round(time.monotonic()-start, 2), flush=True)


if __name__ == '__main__':
    RUNS.mkdir(exist_ok=True)
    for name in sys.argv[1:]:
        for method in MODES:
            fit(name, method)
