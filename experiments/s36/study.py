"""Evaluate frozen leave-one-book-out gates."""

from collections import Counter, defaultdict
from pathlib import Path

import torch

from experiments.s34.study import replay
from experiments.s35.study import data, tensors
from genesis.evaluation import save
from genesis.trust import network

ROOT = Path(__file__).resolve().parent


@torch.no_grad()
def evaluate():
    torch.set_num_threads(1)
    rows = replay(ROOT)
    weights = torch.load(ROOT.parent / "s35/trust.pt", weights_only=True)
    net = network().eval()
    samples = data("s36")
    totals = defaultdict(lambda: [0, 0])
    for book in sorted({r[0] for r in samples}):
        subset = [r for r in samples if r[0] == book]
        x, _ = tensors(subset)
        flags = {
            "raw": torch.zeros(len(x), dtype=torch.bool),
            "coverage": x[:, 3] > 0.5,
        }
        for seed in (35, 36, 37):
            net.load_state_dict(weights[book, "mlp", seed])
            flags[f"mlp{seed}"] = net(x) <= 0
        for name, blocked in flags.items():
            paired = {}
            for (_, case, i, s, z, f, b), alarm in zip(
                subset, blocked.tolist(), strict=True
            ):
                if case != "copy":
                    assert paired.setdefault((i, s), (z, alarm)) == (z, alarm)
                counts = totals[book, case, str(s), name]
                counts[0] += alarm
                counts[1] += 0 if alarm else f - b
    for (book, case, s, name), (a, d) in totals.items():
        rows.append(
            {
                "dataset": "s36",
                "book": book,
                "case": case,
                "seed": s,
                "method": name,
                "alarms": a,
                "delta": d,
            }
        )
    return rows


if __name__ == "__main__":
    rows = evaluate()
    save(ROOT / "by_book.csv", rows)
    sums = Counter()
    for row in rows:
        key = tuple(row[k] for k in ("dataset", "case", "method", "seed"))
        for field in ("alarms", "delta"):
            sums[key, field] += row[field]
    save(
        ROOT / "summary.csv",
        [
            {
                "dataset": d,
                "case": c,
                "method": m,
                "seed": s,
                "alarms": sums[(d, c, m, s), "alarms"],
                "delta": sums[(d, c, m, s), "delta"],
            }
            for d, c, m, s in sorted({k for k, _ in sums})
        ],
    )
