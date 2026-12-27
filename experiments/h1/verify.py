"""Verify pilot schedules, raw curves, aggregates and probe results."""

import csv
import math
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read(filename):
    with (ROOT / filename).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def verify():
    records = read("results.csv")
    assert len(records) == 12
    assert len({r["text_sha256"] for r in records}) == 1
    for seed in ("41", "42", "43"):
        selected = [r for r in records if r["seed"] == seed]
        assert len(selected) == 4 and len({r["first100"] for r in selected}) == 1
        schedules = []
        for row in selected:
            label = row["label"]
            trace = read(f"{label}-{seed}.csv")
            assert len(trace) == int(row["steps"])
            assert len(trace) * 512 == int(row["tokens"])
            assert all(
                math.isfinite(float(t[k])) for t in trace for k in ("loss", "grad")
            )
            assert trace[99]["schedule"] == row["first100"]
            schedules.append([t["schedule"] for t in trace[:100]])
            assert int(row["val_tokens"]) == 9984 and int(row["unknown"]) == 150
            assert math.isclose(math.exp(float(row["val_loss"])), float(row["ppl"]))
            assert float(row["train_first10"]) > float(row["train_last10"])
        assert all(s == schedules[0] for s in schedules)
        ref = {r["label"]: r for r in selected}
        assert (
            abs(
                float(ref["transformer"]["params"]) / float(ref["gru_one"]["params"])
                - 1
            )
            < 0.01
        )
        assert (
            abs(
                float(ref["transformer"]["estimated_train_flops"])
                / float(ref["gru_compute"]["estimated_train_flops"])
                - 1
            )
            < 0.01
        )
    for summary in read("summary.csv"):
        subset = [r for r in records if r["label"] == summary["label"]]
        assert len(subset) == 3
        for key, value in summary.items():
            if key == "label":
                continue
            fn = statistics.stdev if key.endswith("_sd") else statistics.mean
            expected = fn(float(r[key.removesuffix("_sd")]) for r in subset)
            assert math.isclose(float(value), expected, abs_tol=1e-10)
    curve = read("overfit.csv")
    assert len(curve) == 101 and float(curve[-1]["loss"]) < float(curve[0]["loss"])
    assert int(read("probe.csv")[0]["params"]) == 29031360


if __name__ == "__main__":
    verify()
