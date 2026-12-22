import csv, math
from assess import ROOT, load
from scale import corpus, stream


def read(name):
    with (ROOT / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def verify():
    stream(*corpus())
    trace = read("train-1000.csv")
    assert trace[:250] == read("../s27/train-1000.csv")
    assert [int(r["step"]) for r in trace] == list(range(1, 1259))
    assert all(math.isfinite(float(r["loss"])) for r in trace)
    assert sum(p.numel() for p in load("full").parameters()) == 10010000
    rows = read("fragments.csv")
    summary = read("summary.csv")
    assert len(rows) == 2304 and len(summary) == 9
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
        if r["mode"] in ("small", "early"):
            ref = {"small": (12.427634, 6.779352), "early": (12.234658, 6.729344)}[
                r["mode"]
            ]
            assert abs(100 * k / h - ref[0]) < 1e-5 and abs(bits / n - ref[1]) < 1e-5
    print(
        "Verified S27 prefix, full stream, weights, nine evaluations and two historical baselines"
    )


if __name__ == "__main__":
    verify()
