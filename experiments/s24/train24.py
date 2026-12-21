"""Randomize one vs two steps inside each sequence at the S23 budget."""
import csv
import hashlib
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RUNS = ROOT / 'runs'
sys.path.insert(0, str(ROOT.parent / 's23'))
import evaluate23 as prev
from train23 import EARLY, FULL, base, s, torch, ev

BUDGET = {EARLY: 1919693, FULL: 9659880}


def schedule(lengths, extra, generator):
    """Spread an exact number of second steps across sequences, then shuffle within each."""
    total = int(lengths.sum())
    if not 0 <= extra <= total:
        raise ValueError(extra)
    cumulative = (lengths.cumsum(0) * extra + total//2) // total
    counts = cumulative.diff(prepend=torch.zeros(1, dtype=torch.long))
    valid = torch.arange(s.L)[None, :] < lengths[:, None]
    keys = torch.rand(valid.shape, generator=generator).masked_fill_(~valid, 2.)
    ranks = keys.argsort(1).argsort(1)
    return valid.long() + (ranks < counts[:, None]).long()


def plan(data):
    lengths = (data[:, 1:] != -100).sum(1)
    g = torch.Generator().manual_seed(24)
    chunks = []
    start = targets = updates = 0
    for end, goal in ((20000, EARLY), (len(data), FULL)):
        part = lengths[start:end]
        assert int(part.sum()) == goal - targets
        chunks.append(schedule(part, BUDGET[goal]-updates-int(part.sum()), g))
        start, targets, updates = end, goal, BUDGET[goal]
    return torch.cat(chunks)


def variable(model, x, ticks):
    """Zero ticks denote right padding. Each row has its own readout positions."""
    ends = ticks.cumsum(1)
    rows, cols = (ticks > 0).nonzero(as_tuple=True)
    seq = model.emb.weight.new_zeros((len(x), int(ends[:, -1].max()), model.emb.embedding_dim))
    seq[rows, (ends-ticks)[rows, cols]] = model.emb(x[rows, cols])
    if isinstance(model, s.Single):
        state = tuple(v.expand(len(x), *v.shape[1:]) for v in model.cell.initialize_state())
        out = []
        for token in seq.unbind(1):
            y, state = model.cell(token, state)
            out.append(y)
        hidden = torch.stack(out, 1)
    else:
        hidden = model.core(seq)[0]
    return model.head(hidden[torch.arange(len(x))[:, None], ends-1])


def update(model, opt, batch, ticks):
    opt.zero_grad(set_to_none=True)
    logits = variable(model, batch[:, :-1], ticks)
    loss = base.F.cross_entropy(logits.flatten(0, 1), batch[:, 1:].flatten(), ignore_index=-100)
    loss.backward()
    base.nn.utils.clip_grad_norm_(model.parameters(), 1, error_if_nonfinite=True)
    opt.step()
    return loss.item()


def train(kind):
    assert s.SEED == 42
    data = base.stream('once')
    ticks = plan(data)
    model = s.model(kind)
    opt = torch.optim.AdamW(model.parameters(), lr=.001)
    seen = updates = 0
    digest = hashlib.sha256()
    start = time.monotonic()
    with (ROOT / f'{kind}.csv').open('w', newline='') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow(('step','targets','updates','digest','loss','seconds'))
        pairs = zip(data.split(base.BATCH), ticks.split(base.BATCH), strict=True)
        for step, (batch, n) in enumerate(pairs, 1):
            loss = update(model, opt, batch, n)
            seen += int((batch[:, 1:] != -100).sum())
            updates += int(n.sum())
            digest.update(n.byte().numpy().tobytes())
            if seen in BUDGET:
                assert updates == BUDGET[seen]
                torch.save(model.state_dict(), RUNS / f'{kind}-{seen}.pt')
            out.writerow((step, seen, updates, digest.hexdigest(), loss, time.monotonic()-start))
            if step % 25 == 0 or step == 1:
                f.flush()
    assert seen == FULL


if __name__ == '__main__':
    RUNS.mkdir(exist_ok=True)
    for name in sys.argv[1:]:
        train(name)
