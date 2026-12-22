"""Matched short-budget scaling runs."""

import hashlib
import math
import random
import time
from collections import Counter
from pathlib import Path

import numpy as np
import torch
from torch.nn import functional as F

from benchmarks.replay import EXP, books
from genesis.evaluation import save
from genesis.models import CTM, GRU

ROOT = Path(__file__).resolve().parent
LOCAL = ROOT.parents[1] / "runs" / "s39"
CONFIG = [(GRU, 196), (CTM, 216), (GRU, 1000), (CTM, 1276)]
STEPS = 96


def corpus():
    docs = dict(books(EXP / "s18"))
    train = [d for k, d in docs.items() if k not in (23950, 25327, 24032)]
    vocab = ["<unk>"] + [c for c, _ in Counter("".join(train)).most_common(1999)]
    ids = {c: i for i, c in enumerate(vocab)}
    han = torch.tensor([len(c) == 1 and "一" <= c <= "鿿" for c in vocab])

    def encode(d):
        return torch.tensor([ids.get(c, 0) for c in d])

    test = {
        k: encode(d[32768 : 32768 + 64 * 33]).reshape(64, 33)
        for k, d in [*books(EXP / "s19"), (23950, docs[23950]), (25327, docs[25327])]
    }
    rng = random.Random(39)
    samples = []
    for _ in range(STEPS * 16):
        d = rng.choice(train)
        i = rng.randrange(len(d) - 32)
        samples.append(encode(d[i : i + 33]))
    return torch.stack(samples).reshape(STEPS, 16, 33), test, han


@torch.no_grad()
def evaluate(net, test, han, meta):
    net.eval()
    rows = []
    for book, b in test.items():
        x, y = b[:, :-1], b[:, 1:]
        logits = net(x)
        for mode, p, t in [
            ("all", logits, y),
            ("long", logits[:, -4:], y[:, -4:]),
            ("short", net(x[:, -8:])[:, -4:], y[:, -4:]),
        ]:
            loss = F.cross_entropy(
                p.transpose(1, 2), t, ignore_index=0, reduction="none"
            ) / math.log(2)
            assert torch.isfinite(loss).all()
            for i, (n, h, c, bits) in enumerate(
                zip(
                    (t != 0).sum(1),
                    han[t].sum(1),
                    ((p.argmax(-1) == t) & han[t]).sum(1),
                    loss.sum(1),
                    strict=True,
                )
            ):
                rows.append(
                    {
                        **meta,
                        "book": book,
                        "mode": mode,
                        "fragment": i,
                        "known": int(n),
                        "han": int(h),
                        "hits": int(c),
                        "bits": float(bits),
                    }
                )
    net.train()
    return rows


def run():
    torch.set_num_threads(2)
    LOCAL.mkdir(exist_ok=True, parents=True)
    batches, test, han = corpus()
    for seed in (39, 40):
        for cls, width in CONFIG if seed == 39 else CONFIG[::-1]:
            tag = f"{cls.__name__}-{width}-{seed}"
            file = LOCAL / f"{tag}.pt"
            digest = hashlib.sha256(batches.numpy().tobytes()).hexdigest()
            random.seed(seed)
            torch.manual_seed(seed)
            np.random.seed(seed)
            net = cls(width=width)
            opt = torch.optim.AdamW(net.parameters(), lr=0.001)
            params = sum(p.numel() for p in net.parameters())
            rows = []
            elapsed = 0.0
            known = 0
            for step, b in enumerate(batches, 1):
                start = time.perf_counter()
                opt.zero_grad(set_to_none=True)
                y = b[:, 1:]
                loss = F.cross_entropy(
                    net(b[:, :-1]).transpose(1, 2), y, ignore_index=0
                )
                loss.backward()
                torch.nn.utils.clip_grad_norm_(
                    net.parameters(), 1, error_if_nonfinite=True
                )
                opt.step()
                elapsed += time.perf_counter() - start
                known += int((y != 0).sum())
                if step in (24, STEPS):
                    meta = {
                        "model": cls.__name__,
                        "width": width,
                        "params": params,
                        "seed": seed,
                        "step": step,
                        "targets": known,
                        "seconds": round(elapsed, 4),
                        "schedule": digest,
                    }
                    rows.extend(evaluate(net, test, han, meta))
                    print(tag, step, params, elapsed, flush=True)
            save(ROOT / f"{tag}.csv", rows)
            torch.save({"model": net.state_dict(), "digest": digest}, file)


if __name__ == "__main__":
    run()
