"""Aggregate held-out scores, checking common budgets and paired targets."""

import csv
from collections import defaultdict
from pathlib import Path

from genesis.evaluation import save

ROOT = Path(__file__).resolve().parent


def aggregate():
    groups = defaultdict(list)
    budgets = {}
    denominators = {}
    schedules = set()
    files = sorted([*ROOT.glob("GRU-*.csv"), *ROOT.glob("CTM-*.csv")])
    assert len(files) == 8
    for path in files:
        with path.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                model, width, seed, step, book, mode, fragment = (
                    row[k]
                    for k in (
                        "model",
                        "width",
                        "seed",
                        "step",
                        "book",
                        "mode",
                        "fragment",
                    )
                )
                schedules.add(row["schedule"])
                assert budgets.setdefault(step, row["targets"]) == row["targets"]
                key = book, fragment, mode == "all"
                pair = row["known"], row["han"]
                assert denominators.setdefault(key, pair) == pair
                for scope in (book, "all"):
                    groups[model, width, seed, step, scope, mode].append(row)
    assert len(schedules) == 1 and len(groups) == 8 * 2 * 5 * 3
    output = []
    for (model, width, seed, step, scope, mode), rows in sorted(groups.items()):
        expected = 256 if scope == "all" else 64
        assert len(rows) == len({(r["book"], r["fragment"]) for r in rows}) == expected
        known, han, hits = (
            sum(int(r[k]) for r in rows) for k in ("known", "han", "hits")
        )
        bpc = sum(float(r["bits"]) for r in rows) / known
        output.append(
            {
                "model": model,
                "width": width,
                "params": rows[0]["params"],
                "seed": seed,
                "step": step,
                "book": scope,
                "mode": mode,
                "known": known,
                "han": han,
                "hits": hits,
                "accuracy_pct": round(100 * hits / han, 5),
                "bpc": round(bpc, 6),
                "targets": budgets[step],
                "seconds": rows[0]["seconds"],
            }
        )
    return output


if __name__ == "__main__":
    save(ROOT / "summary.csv", aggregate())
