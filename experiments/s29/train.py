"""S29: S28 data and initialization with S24 per-character depth."""

import csv, hashlib, sys, time
from pathlib import Path
import torch
from torch.nn import functional as F
from genesis.models import GRU
from genesis.training import checkpoint
from genesis.evaluation import save
from experiments.s28.scale import corpus, stream, FULL as STREAM_HASH

ROOT = Path(__file__).resolve().parent
RUN = ROOT / "runs"
EARLY, FULL = 1279793, 6439616
BUDGET = {EARLY: 1919693, FULL: 9659880}


def schedule(lengths, extra, generator):
    """Spread an exact number of second steps across sequences, then shuffle within each."""
    total = int(lengths.sum())
    if not 0 <= extra <= total:
        raise ValueError(extra)
    cumulative = (lengths.cumsum(0) * extra + total // 2) // total
    counts = cumulative.diff(prepend=torch.zeros(1, dtype=torch.long))
    valid = torch.arange(64)[None, :] < lengths[:, None]
    keys = torch.rand(valid.shape, generator=generator).masked_fill_(~valid, 2.0)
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
        chunks.append(schedule(part, BUDGET[goal] - updates - int(part.sum()), g))
        start, targets, updates = end, goal, BUDGET[goal]
    return torch.cat(chunks)


def batches():
    docs, vocab = corpus()
    data = stream(docs, vocab)
    ticks = plan(data)
    assert torch.equal(ticks > 0, data[:, 1:] != -100)
    with (ROOT.parent / "s24/gru.csv").open(encoding="utf-8") as f:
        reference = list(csv.DictReader(f))
    digest = hashlib.sha256()
    targets = updates = 0
    result = []
    for b, n, r in zip(data.split(80), ticks.split(80), reference, strict=True):
        digest.update(n.byte().numpy().tobytes())
        targets += int((n > 0).sum())
        updates += int(n.sum())
        assert (targets, updates, digest.hexdigest()) == (
            int(r["targets"]),
            int(r["updates"]),
            r["digest"],
        )
        result.append((b, n.clamp_min(1), targets, updates))
    return result, vocab, digest.hexdigest()


def train(resume):
    RUN.mkdir(exist_ok=True)
    torch.set_num_threads(2)
    torch.manual_seed(42)
    data, vocab, digest = batches()
    print("Verified", len(data), digest, flush=True)
    m = GRU(width=1000)
    opt = torch.optim.AdamW(m.parameters(), lr=0.001)
    path = RUN / "last.pt"
    trace = []
    signature = (STREAM_HASH, digest, vocab)
    if resume:
        state = torch.load(path, weights_only=True)
        assert state["signature"] == signature
        m.load_state_dict(state["model"])
        opt.load_state_dict(state["optimizer"])
        torch.set_rng_state(state["rng"])
        trace = state["trace"]
        assert all(int(v["step"]) == len(trace) for v in opt.state.values())
    elif path.exists():
        raise FileExistsError("Use --resume")
    start = time.perf_counter() - (trace[-1]["seconds"] if trace else 0)
    for step, (b, n, targets, updates) in enumerate(data, 1):
        if step <= len(trace):
            continue
        opt.zero_grad(set_to_none=True)
        logits = m(b[:, :-1].clamp_min(0), n)
        loss = F.cross_entropy(logits.flatten(0, 1), b[:, 1:].flatten())
        loss.backward()
        torch.nn.utils.clip_grad_norm_(m.parameters(), 1, error_if_nonfinite=True)
        opt.step()
        trace.append(
            dict(
                step=step,
                targets=targets,
                updates=updates,
                loss=loss.item(),
                seconds=time.perf_counter() - start,
            )
        )
        if step == 1 or step % 25 == 0 or step == len(data):
            checkpoint(
                path,
                dict(
                    signature=signature,
                    model=m.state_dict(),
                    optimizer=opt.state_dict(),
                    rng=torch.get_rng_state(),
                    trace=trace,
                ),
            )
            print(trace[-1], flush=True)
        if targets in BUDGET:
            torch.save(m.state_dict(), RUN / f"gru-{targets}.pt")
    save(ROOT / "train.csv", trace)


if __name__ == "__main__":
    train("--resume" in sys.argv)
