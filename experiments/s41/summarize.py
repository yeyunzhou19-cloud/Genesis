"""Verify S40 baseline and aggregate paired S41 contrasts."""

import csv

import numpy as np

from experiments.s40.evaluate import metrics, paired
from experiments.s41.study import MODES, ROOT
from genesis.evaluation import save


def read(path):
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def summarize():
    rows = read(ROOT / "fragments.csv") + read(ROOT / "optional.csv")
    modes = (*MODES, "optional")
    fields = ("known", "correct", "han", "hits", "bits")
    groups = {m: {} for m in modes}
    assert len(rows) == len(modes) * 256
    for book in ("25124", "25248"):
        for m in modes:
            subset = [r for r in rows if r["book"] == book and r["mode"] == m]
            assert [int(r["fragment"]) for r in subset] == list(range(128))
            groups[m][book] = np.array([[float(r[k]) for k in fields] for r in subset])
        ref = read(ROOT.parent / "s40/fragments-1258.csv")
        expected = [
            [float(r[k]) for k in fields]
            for r in ref
            if r["book"] == book and r["model"] == "ctm"
        ]
        np.testing.assert_allclose(groups["one"][book], expected, atol=0.001, rtol=0)
    summary = []
    for m, books in groups.items():
        for book, a in [*books.items(), ("pooled", np.vstack(list(books.values())))]:
            v = a.sum(0)
            summary.append(
                {
                    "book": book,
                    "mode": m,
                    "steps": np.mean(
                        [
                            sum(map(int, r["ticks"]))
                            for r in rows
                            if r["mode"] == m and book in ("pooled", r["book"])
                        ]
                    ),
                    "han": int(v[2]),
                    "hits": int(v[3]),
                    **{k: round(x, 6) for k, x in metrics(v).items()},
                }
            )
    pairs = []
    for left, right in (
        [(m, "one") for m in modes[1:]]
        + [("gate", m) for m in MODES[2:7]]
        + [("branch", "gate")]
    ):
        for row in paired(groups[left], groups[right]):
            pairs.append({"left": left, "right": right, **row})
    return summary, pairs


if __name__ == "__main__":
    summary, pairs = summarize()
    save(ROOT / "summary.csv", summary)
    save(ROOT / "paired.csv", pairs)
