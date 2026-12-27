"""H1 CPU pilot. No corpus or trained parameters are exported."""

import argparse
import csv
import hashlib
import json
import math
import resource
import statistics
import subprocess
import sys
import time
import tomllib
from dataclasses import replace
from pathlib import Path

import torch
from torch.nn import functional as F

from experiments.s28.scale import books
from genesis.evaluation import save
from genesis.registry import build_model
from genesis.training import Config, train

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
RUN = REPO / "runs/h1"
LABELS = ("transformer", "gru_one", "gru_compute", "gru_random")


def data():
    text = next(d for k, d in books("s18") if k == 23818)[:100000]
    assert len(text) == 100000
    vocab = sorted(set(text[:90000]))
    ids = {c: i + 1 for i, c in enumerate(vocab)}
    return text, len(ids) + 1, torch.tensor([ids.get(c, 0) for c in text])


def config(name):
    raw = tomllib.loads((REPO / f"configs/{name}.toml").read_text(encoding="utf-8"))
    seeds = raw.pop("seeds")
    return Config(**raw), seeds


def gru_width(v, n):
    return min(range(1, 256), key=lambda w: abs(2 * w * v + 6 * w * w + 8 * w + v - n))


def gru_ops(w, v, depth):
    return 2 * (6 * w * w * depth + w * v)


def probe(big=False):
    torch.manual_seed(42)
    _, v, ids = data()
    cfg, _ = config("h1-30m" if big else "h1-smoke")
    m = build_model(cfg, v)
    batch = ids[: cfg.batch * (cfg.length + 1)].reshape(cfg.batch, -1)
    opt = None if big else torch.optim.AdamW(m.parameters(), lr=cfg.lr)
    curve = []
    for step in range(1 if big else 101):
        m.zero_grad(set_to_none=True)
        loss = F.cross_entropy(m(batch[:, :-1]).transpose(1, 2), batch[:, 1:])
        loss.backward()
        assert all(
            p.grad is not None and torch.isfinite(p.grad).all() for p in m.parameters()
        )
        norm = torch.nn.utils.clip_grad_norm_(
            m.parameters(), 1, error_if_nonfinite=True
        )
        curve.append(
            {
                "step": step,
                "loss": loss.item(),
                "grad": norm.item(),
                "params": m.parameter_count(),
                "vocab": v,
                "forward_flops": m.estimate_flops(cfg.length),
            }
        )
        if opt is not None and step < 100:
            opt.step()
    if not big:
        assert curve[-1]["loss"] < curve[0]["loss"]
    save(ROOT / ("probe.csv" if big else "overfit.csv"), curve)
    print(curve[0], curve[-1], flush=True)


def trial(label, seed):
    text, v, ids = data()
    cfg, _ = config("h1-smoke")
    reference = build_model(cfg, v)
    ops = reference.estimate_flops(cfg.length) // cfg.length
    if label != "transformer":
        width = gru_width(v, reference.parameter_count())
        steps = (
            round(cfg.steps * ops / gru_ops(width, v, 1))
            if label == "gru_compute"
            else cfg.steps
        )
        cfg = replace(
            cfg,
            model="gru",
            width=width,
            steps=steps,
            tick_policy="random" if label == "gru_random" else "one",
        )
        ops = gru_ops(width, v, 1) if label != "gru_random" else None
    trace = []
    h = hashlib.sha256()

    def log(step, indices, loss, norm):
        h.update(indices.numpy().tobytes())
        trace.append(
            {"step": step, "loss": loss, "grad": norm, "schedule": h.hexdigest()}
        )

    path = RUN / label
    start = time.perf_counter()
    model = train(text, cfg, seed, path, on_step=log).eval()
    elapsed = time.perf_counter() - start
    save(ROOT / f"{label}-{seed}.csv", trace)
    with (path / str(seed) / "metrics.csv").open(encoding="utf-8") as f:
        metrics = list(csv.DictReader(f))
    save(ROOT / f"validation-{label}-{seed}.csv", metrics)
    valid = ids[90000:].unfold(0, cfg.length + 1, cfg.length)
    losses = hits = 0
    y = valid[:, 1:]
    with torch.inference_mode():
        for batch in valid.split(cfg.batch):
            z = model(batch[:, :-1])
            losses += float(
                F.cross_entropy(z.transpose(1, 2), batch[:, 1:], reduction="sum")
            )
            hits += int((z.argmax(-1) == batch[:, 1:]).sum())
        x = valid[:1, :-1].clone()
        times = []
        for _ in range(23):
            start = time.perf_counter()
            model(x)
            times.append(1000 * (time.perf_counter() - start))
    tokens = cfg.steps * cfg.batch * cfg.length
    ce = losses / y.numel()
    assert math.isfinite(ce)
    stats = {
        "label": label,
        "seed": seed,
        "width": cfg.width,
        "params": sum(p.numel() for p in model.parameters()),
        "tokens": tokens,
        "steps": cfg.steps,
        "train_first10": statistics.mean(t["loss"] for t in trace[:10]),
        "train_last10": statistics.mean(t["loss"] for t in trace[-10:]),
        "max_grad": max(t["grad"] for t in trace),
        "val_loss": ce,
        "ppl": math.exp(ce),
        "accuracy": hits / y.numel(),
        "val_tokens": y.numel(),
        "unknown": int((y == 0).sum()),
        "unknown_rate": float((y == 0).double().mean()),
        "seconds": elapsed,
        "tokens_sec": tokens / elapsed,
        "rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
        "latency_ms": statistics.median(times[3:]),
        "estimated_train_flops": 3 * tokens * ops if ops else None,
        "vocab": v,
        "text_sha256": hashlib.sha256(text.encode()).hexdigest(),
        "first100": trace[99]["schedule"],
    }
    (path / f"{seed}.json").write_text(json.dumps(stats), encoding="utf-8")
    print(label, seed, ce, elapsed, flush=True)


def run():
    _, seeds = config("h1-smoke")
    rows = []
    for seed in seeds:
        for label in LABELS:
            subprocess.run(
                [sys.executable, "-m", "experiments.h1.run", label, str(seed)],
                check=True,
            )
            rows.append(
                json.loads((RUN / label / f"{seed}.json").read_text(encoding="utf-8"))
            )
        assert len({r["first100"] for r in rows if r["seed"] == seed}) == 1
        save(ROOT / "results.csv", rows)
    avg = []
    for label in LABELS:
        subset = [r for r in rows if r["label"] == label]
        row = {"label": label}
        for k in (
            "params",
            "tokens",
            "train_first10",
            "train_last10",
            "val_loss",
            "ppl",
            "accuracy",
            "tokens_sec",
            "rss_mib",
            "latency_ms",
        ):
            vals = [r[k] for r in subset]
            row[k] = statistics.mean(vals)
            row[k + "_sd"] = statistics.stdev(vals)
        avg.append(row)
    save(ROOT / "summary.csv", avg)


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("probe", "overfit", "run", *LABELS))
    parser.add_argument("seed", type=int, nargs="?")
    args = parser.parse_args()
    if args.action == "run":
        run()
    elif args.action in LABELS:
        trial(args.action, args.seed)
    else:
        probe(args.action == "probe")
