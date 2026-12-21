"""Train one model at two depths, balanced in pairs of successive batches."""
import csv
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RUNS = ROOT / 'runs'
sys.path.insert(0, str(ROOT.parent / 's22'))
from train22 import FULL, EARLY, base, forward, s, torch, ev


def schedule(count):
    if count % 2:
        raise ValueError(count)
    rng = random.Random(23)
    for _ in range(count // 2):
        first = rng.choice((1, 2))
        yield first
        yield 3 - first


def update(model, opt, batch, ticks):
    opt.zero_grad(set_to_none=True)
    logits = forward(model, batch[:, :-1].clamp_min(0), ticks)
    loss = base.F.cross_entropy(logits.flatten(0, 1), batch[:, 1:].flatten(), ignore_index=-100)
    loss.backward()
    base.nn.utils.clip_grad_norm_(model.parameters(), 1, error_if_nonfinite=True)
    opt.step()
    return loss.item()


def train(kind):
    assert s.SEED == 42
    batches = base.stream('once').split(base.BATCH)
    model = s.model(kind)
    opt = torch.optim.AdamW(model.parameters(), lr=.001)
    seen = updates = 0
    start = time.monotonic()
    with (ROOT / f'{kind}.csv').open('w', newline='') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow(('step', 'ticks', 'targets', 'updates', 'loss', 'seconds'))
        for step, (batch, ticks) in enumerate(zip(batches, schedule(len(batches)), strict=True), 1):
            loss = update(model, opt, batch, ticks)
            count = int((batch[:, 1:] != -100).sum())
            seen += count
            updates += ticks * count
            if seen in (EARLY, FULL):
                torch.save(model.state_dict(), RUNS / f'{kind}-{seen}.pt')
            out.writerow((step, ticks, seen, updates, loss, time.monotonic()-start))
            if step % 25 == 0 or step == 1:
                f.flush()
    assert seen == FULL


if __name__ == '__main__':
    RUNS.mkdir(exist_ok=True)
    for kind in sys.argv[1:]:
        train(kind)
