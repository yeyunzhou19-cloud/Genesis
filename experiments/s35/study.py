"""Leave one book out, training only on S33 and testing only on S34."""

from collections import defaultdict
from pathlib import Path

import torch

from experiments.s34.study import read
from genesis.evaluation import save
from genesis.trust import features, fit

ROOT = Path(__file__).resolve().parent


def data(stage):
    folder = ROOT.parent / stage
    history = defaultdict(list)
    inputs = {}
    for r in read(folder, "signals.csv"):
        book, case, i = r["book"], r["case"], int(r["fragment"])
        h = history[book, case]
        assert len(h) == i
        if i >= 32:
            inputs[book, case, i] = features(h)
        h.append((int(r["matches"]), int(r["joint"])))
    rows = []
    for r in read(folder, "fragments.csv"):
        if r["mode"] == "id":
            key = r["book"], r["case"], int(r["fragment"])
            rows.append(
                (*key, int(r["seed"]), inputs[key], int(r["fixed"]), int(r["broken"]))
            )
    return rows


def fold(train, test, book):
    return [r for r in train if r[0] != book], [r for r in test if r[0] == book]


def tensors(rows):
    return torch.tensor([r[4] for r in rows]), torch.tensor(
        [r[5:] for r in rows], dtype=torch.float
    )


def run():
    torch.set_num_threads(1)
    train, test = data("s33"), data("s34")
    weights = {}
    totals = defaultdict(lambda: [0, 0])
    for book in sorted({r[0] for r in test}):
        tr, te = fold(train, test, book)
        x, y = tensors(tr)
        u, _ = tensors(te)
        # A simple coverage control checks for a synthetic data shortcut.
        modes = {"coverage": u[:, 3] > 0.5}
        for label, mask in [
            ("mlp", torch.ones(6)),
            ("rate", torch.tensor([1, 0, 1, 0, 1, 0])),
        ]:
            for seed in (35, 36, 37):
                net = fit(x * mask, y, seed)
                weights[book, label, seed] = net.state_dict()
                with torch.no_grad():
                    modes[f"{label}{seed}"] = net(u * mask) <= 0
        for method, flags in modes.items():
            for (_, case, _, reviewer, _, f, b), flag in zip(
                te, flags.tolist(), strict=True
            ):
                v = totals[book, case, reviewer, method]
                v[0] += flag
                v[1] += 0 if flag else f - b
    torch.save(weights, ROOT / "trust.pt")
    for r in read(ROOT.parent / "s34", "by_book.csv"):
        if r["dataset"] == "s34":
            totals[r["book"], r["case"], int(r["seed"]), r["method"]] = [
                int(r["alarms"]),
                int(r["delta"]),
            ]
    rows = []
    agg = defaultdict(lambda: [0, 0])
    for (book, case, reviewer, method), (alarms, delta) in sorted(totals.items()):
        rows.append(
            {
                "book": book,
                "case": case,
                "reviewer": reviewer,
                "method": method,
                "alarms": alarms,
                "delta": delta,
            }
        )
        v = agg[case, reviewer, method]
        v[0] += alarms
        v[1] += delta
    save(ROOT / "by_book.csv", rows)
    save(
        ROOT / "summary.csv",
        [
            {"case": c, "reviewer": s, "method": m, "alarms": a, "delta": d}
            for (c, s, m), (a, d) in sorted(agg.items())
        ],
    )


if __name__ == "__main__":
    run()
