import csv
import math
from .evaluate import ROOT, load, EARLY, FULL
from .train import batches


def read(name):
    with (ROOT / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def verify():
    data, _, _ = batches()
    for i, (row, (_, _, n, u)) in enumerate(
        zip(read("train.csv"), data, strict=True), 1
    ):
        assert (int(row["step"]), int(row["targets"]), int(row["updates"])) == (i, n, u)
        assert math.isfinite(float(row["loss"]))
    for n in (EARLY, FULL):
        assert sum(p.numel() for p in load(n).parameters()) == 10010000
    rows = read("fragments.csv")
    assert len(rows) == 14 * 256
    summary = [r for r in read("summary.csv") if not r["mode"].startswith("s28_")]
    assert len(summary) == 14
    for r in summary:
        g = [x for x in rows if (x["split"], x["mode"]) == (r["split"], r["mode"])]
        assert {(int(x["book"]), int(x["fragment"])) for x in g} == {
            (b, i) for b in (25124, 25248) for i in range(128)
        }
        n, c, h, k, bits = [
            sum(float(x[key]) for x in g)
            for key in ("known", "correct", "han", "hits", "bits")
        ]
        assert h == int(r["han"]) == (12955 if r["split"] == "s19" else 13171)
        assert k == int(r["hits"])
        for key, value in [
            ("han_pct", 100 * k / h),
            ("known_pct", 100 * c / n),
            ("bpc", bits / n),
        ]:
            assert abs(value - float(r[key])) < 0.00000051
    print("Verified 1258 batches, two models and 14 evaluations")


if __name__ == "__main__":
    verify()
