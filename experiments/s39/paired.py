"""Within-book paired bootstrap, sharing sampled fragments across seeds and models."""

import csv

import numpy as np

from experiments.s39.summarize import ROOT
from genesis.evaluation import save


def paired():
    rng = np.random.default_rng(39)
    draws = rng.integers(64, size=(5000, 4, 64))
    stats = {}
    for path in sorted(ROOT.glob("*-*-*.csv")):
        with path.open(encoding="utf-8") as f:
            rows = [r for r in csv.DictReader(f) if r["step"] == "96"]
        model, width, seed = path.stem.split("-")
        for mode in ["all", "long", "short"]:
            block = sorted(
                [r for r in rows if r["mode"] == mode],
                key=lambda r: (int(r["book"]), int(r["fragment"])),
            )
            values = np.array(
                [[float(r[k]) for k in ("bits", "known", "hits", "han")] for r in block]
            ).reshape(4, 64, 4)
            sample = sum(
                v[i].sum(1)
                for v, i in zip(values, draws.transpose(1, 0, 2), strict=True)
            )
            bits, known, hits, han = np.vstack([values.sum((0, 1)), sample]).T
            stats[model + width, mode, seed] = np.stack(
                [bits / known, hits / han * 100]
            )
    out = []

    def compare(a, b, x, y):
        delta = np.mean([stats[a, x, s] - stats[b, y, s] for s in ("39", "40")], axis=0)
        for metric, d in zip(("bpc", "han_pp"), delta, strict=True):
            lo, hi = np.quantile(d[1:], [0.025, 0.975])
            out.append(
                {
                    "first": a,
                    "second": b,
                    "mode_a": x,
                    "mode_b": y,
                    "metric": metric,
                    "difference": round(d[0], 5),
                    "low": round(lo, 5),
                    "high": round(hi, 5),
                }
            )

    for a, b in [
        ("GRU1000", "GRU196"),
        ("CTM1276", "CTM216"),
        ("CTM216", "GRU196"),
        ("CTM1276", "GRU1000"),
    ]:
        compare(a, b, "all", "all")
    for a in ("GRU196", "GRU1000", "CTM216", "CTM1276"):
        compare(a, a, "short", "long")
    return out


if __name__ == "__main__":
    save(ROOT / "paired.csv", paired())
