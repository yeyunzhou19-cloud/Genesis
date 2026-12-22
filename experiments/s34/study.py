"""Replay three detectors over the same source reports."""

import csv
from collections import Counter
from pathlib import Path

from genesis.adaptive import Adaptive
from genesis.drift import Agreement
from genesis.evaluation import save

ROOT = Path(__file__).resolve().parent


def read(folder, name):
    with (folder / name).open(encoding="utf-8") as f:
        yield from csv.DictReader(f)


def replay(folder):
    out = []
    for name, factory in [
        ("fixed95", Agreement),
        ("fixed70", lambda: Agreement(threshold=0.7)),
        ("adaptive", Adaptive),
    ]:
        states = {}
        flags = {}
        counts = Counter()
        for r in read(folder, "signals.csv"):
            key = r["book"], r["case"]
            if key not in states:
                states[key] = factory()
            flag = states[key].step(int(r["matches"]), int(r["joint"]))
            if name == "fixed95":
                assert flag == bool(int(r["alarm"]))
            if int(r["fragment"]) >= 32:
                flags[key, r["fragment"]] = flag
                counts[key] += flag
        totals = Counter()
        for r in read(folder, "fragments.csv"):
            key = r["book"], r["case"]
            flag = flags[key, r["fragment"]]
            if r["mode"] == "id":
                delta = int(r["correct"]) - int(r["baseline"])
                totals[key, r["seed"]] += 0 if flag else delta
        for ((book, case), seed), delta in totals.items():
            out.append(
                {
                    "dataset": folder.name,
                    "book": book,
                    "case": case,
                    "seed": seed,
                    "method": name,
                    "alarms": counts[book, case],
                    "delta": delta,
                }
            )
    return out


if __name__ == "__main__":
    rows = replay(ROOT.parent / "s33") + replay(ROOT)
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
