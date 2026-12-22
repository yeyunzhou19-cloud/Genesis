"""Aggregate paired changes across books separately for each policy."""

import csv
from pathlib import Path
from collections import Counter
from genesis.evaluation import save

ROOT = Path(__file__).resolve().parent


def summarize():
    totals = Counter()
    fields = ("known", "correct", "changes", "fixed", "broken")
    with (ROOT / "fragments.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            key = r["case"], r["mode"], r["seed"]
            for field in fields:
                totals[key, field] += int(r[field])
    rows = []
    for case, mode, seed in sorted({k for k, _ in totals}):
        d = {f: totals[(case, mode, seed), f] for f in fields}
        delta = d["fixed"] - d["broken"]
        assert delta == d["correct"] - totals[(case, "anchor", seed), "correct"]
        rows.append(dict(case=case, mode=mode, seed=seed, **d, delta=delta))
    save(ROOT / "summary.csv", rows)


if __name__ == "__main__":
    summarize()
