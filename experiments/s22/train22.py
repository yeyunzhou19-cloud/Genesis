"""Two recurrent steps per target on the S20 seed-42 once stream."""
import copy
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RUNS = ROOT / 'runs'
sys.path.insert(0, str(ROOT.parent / 's21'))
from study21 import forward, base, s, torch, ev

FULL = 6439616
HALF = FULL // 2
EARLY = 1279793


def prefix(batch, count):
    """Retain exactly count effective targets, preserving existing padding."""
    valid = batch[:, 1:] != -100
    if not 0 < count <= int(valid.sum()):
        raise ValueError(count)
    mask = valid.flatten().cumsum(0).reshape_as(valid) > count
    result = batch.clone()
    result[:, 1:].masked_fill_(mask, -100)
    return result[(result[:, 1:] != -100).any(1)]


def update(model, opt, batch):
    opt.zero_grad(set_to_none=True)
    logits = forward(model, batch[:, :-1].clamp_min(0), 2)
    loss = base.F.cross_entropy(logits.flatten(0, 1), batch[:, 1:].flatten(), ignore_index=-100)
    loss.backward()
    base.nn.utils.clip_grad_norm_(model.parameters(), 1, error_if_nonfinite=True)
    opt.step()
    return loss.item()


def fit(kind):
    data = base.stream('once')
    assert s.SEED == 42
    model = s.model(kind)
    opt = torch.optim.AdamW(model.parameters(), lr=.001)
    start = time.monotonic()
    seen = 0
    for step, batch in enumerate(data.split(base.BATCH), 1):
        end = seen + int((batch[:, 1:] != -100).sum())
        if seen < HALF < end:
            # Finish a separate partial batch without changing the full run.
            branch, optimizer = copy.deepcopy((model, opt))
            value = update(branch, optimizer, prefix(batch, HALF-seen))
            torch.save(branch.state_dict(), RUNS / f'{kind}-{HALF}.pt')
            print(kind, step, HALF, value, time.monotonic()-start, flush=True)
            del branch, optimizer
        loss = update(model, opt, batch)
        seen = end
        if seen in (EARLY, HALF, FULL):
            torch.save(model.state_dict(), RUNS / f'{kind}-{seen}.pt')
        if step == 1 or step % 50 == 0 or seen in (EARLY, HALF, FULL):
            print(kind, step, seen, loss, time.monotonic()-start, flush=True)
    assert seen == FULL


if __name__ == '__main__':
    RUNS.mkdir(exist_ok=True)
    for name in sys.argv[1:]:
        fit(name)
