"""Paired net changes and alarm counts, excluding warmup."""

import csv
from collections import Counter
from pathlib import Path

from genesis.evaluation import save

ROOT = Path(__file__).resolve().parent


def read(name):
    with (ROOT / name).open(encoding="utf-8") as f:
        yield from csv.DictReader(f)


def summarize():
    alarms = Counter()
    for r in read("signals.csv"):
        if int(r["fragment"]) >= 32:
            alarms[r["case"]] += int(r["alarm"])
    totals = Counter()
    for r in read("fragments.csv"):
        delta = int(r["correct"]) - int(r["baseline"])
        assert delta == int(r["fixed"]) - int(r["broken"])
        totals[r["case"], r["mode"], r["seed"]] += delta
    save(
        ROOT / "summary.csv",
        [
            {"case": c, "mode": m, "seed": s, "delta": d, "alarms": alarms[c]}
            for (c, m, s), d in sorted(totals.items())
        ],
    )


def sensitivity():
    from genesis.drift import Agreement

    rows = []
    for threshold in (0.70, 0.80, 0.90, 0.95):
        states = {}
        alarms = {}
        for r in read("signals.csv"):
            pair = r["book"], r["case"]
            if pair not in states:
                states[pair] = Agreement(threshold=threshold)
            alarms[pair, r["fragment"]] = states[pair].step(
                int(r["matches"]), int(r["joint"])
            )
        totals = Counter()
        for r in read("fragments.csv"):
            if r["mode"] != "id":
                continue
            c = r["case"]
            alarm = alarms[(r["book"], c), r["fragment"]]
            totals[c, r["seed"]] += (
                0 if alarm else int(r["correct"]) - int(r["baseline"])
            )
        for (case, seed), delta in totals.items():
            count = sum(
                v for ((_, c), i), v in alarms.items() if c == case and int(i) >= 32
            )
            rows.append(
                {
                    "threshold": threshold,
                    "case": case,
                    "seed": seed,
                    "delta": delta,
                    "alarms": count,
                }
            )
    save(ROOT / "sensitivity.csv", rows)


if __name__ == "__main__":
    summarize()
    sensitivity()
