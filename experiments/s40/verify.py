"""Validate the whole trajectory and paired outputs without loading the corpus."""

import csv
import math

import numpy as np

from experiments.s40.evaluate import metrics, paired
from experiments.s40.train import ROOT


def read(path):
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def verify():
    trace = read(ROOT / "train.csv")
    assert len(trace) == 1258
    ref = read(ROOT.parent / "s24/gru.csv")
    for i, (r, b) in enumerate(zip(trace, ref, strict=True), 1):
        assert int(r["step"]) == i and r["targets"] == b["targets"]
        assert all(math.isfinite(float(r[k])) for k in ("loss", "seconds", "grad"))
    assert int(trace[-1]["targets"]) == 6439616
    for step in (250, 1258):
        rows = read(ROOT / f"fragments-{step}.csv")
        assert len(rows) == 512
        totals = read(ROOT / f"summary-{step}.csv")
        results = {}
        for name in ("ctm", "gru"):
            results[name] = {}
            for book in ("25124", "25248"):
                items = [r for r in rows if r["model"] == name and r["book"] == book]
                assert [int(r["fragment"]) for r in items] == list(range(128))
                results[name][book] = np.array(
                    [
                        [
                            float(r[k])
                            for k in ("known", "correct", "han", "hits", "bits")
                        ]
                        for r in items
                    ]
                )
            pooled = np.vstack(list(results[name].values()))
            for book, a in [*results[name].items(), ("pooled", pooled)]:
                (row,) = [r for r in totals if r["book"] == book and r["model"] == name]
                v = a.sum(0)
                assert int(row["han"]) == v[2] and int(row["hits"]) == v[3]
                for k, x in metrics(v).items():
                    assert abs(float(row[k]) - x) < 1e-6
        for a, b in zip(
            paired(results["ctm"], results["gru"]),
            read(ROOT / f"paired-{step}.csv"),
            strict=True,
        ):
            assert a["metric"] == b["metric"] and a["book"] == b["book"]
            for k in ("delta", "low", "high"):
                assert abs(a[k] - float(b[k])) < 2e-6


if __name__ == "__main__":
    verify()
