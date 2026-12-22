import csv
import math
from evaluate import WIDTHS, load
from scale import ROOT, stream, corpus


def rows(file):
    with (ROOT / file).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def verify():
    stream(*corpus())
    data = rows("fragments.csv")
    assert len(data) == 512
    for w, n in zip(WIDTHS, (1018064, 10010000)):
        model = load(w)
        assert sum(p.numel() for p in model.parameters()) == n
        trace = rows(f"train-{w}.csv")
        assert [int(r["step"]) for r in trace] == list(range(1, 251))
        assert all(math.isfinite(float(r["loss"])) for r in trace)
        for book in ("25124", "25248", "pooled"):
            group = [
                r
                for r in data
                if int(r["width"]) == w and book in ("pooled", r["book"])
            ]
            assert len(group) == (256 if book == "pooled" else 128)
            known, correct, han, hits, bits = [
                sum(float(r[k]) for r in group)
                for k in ("known", "correct", "han", "hits", "bits")
            ]
            if book == "pooled":
                assert han == 12955
            expected = dict(
                known_pct=100 * correct / known,
                han_pct=100 * hits / han,
                bpc=bits / known,
            )
            for r in rows("summary.csv"):
                if r["book"] == book:
                    assert (
                        abs(
                            expected[r["metric"]]
                            - float(r["small" if w == 196 else "large"])
                        )
                        < 0.00000051
                    )
    print("Verified parameters, stream, training logs and metrics")


if __name__ == "__main__":
    verify()
