"""Summarise S35 by book and split, with paired bootstrap intervals.

Models: archived ~1M CTMs (existing.csv), CTMs trained in S35 (trained.csv), and the
S34 references (frozen S28 10M GRU and the five-character prefix count model,
experiments/s34/fragments.csv). Metric definitions are those of S34.
"""

import numpy as np

from .common import ARCHIVED, EXP, NEW_TEST, OLD_TEST, TITLES, read_csv, write_csv

KEYS = ("targets", "known", "correct", "han", "hits", "bits", "unknown", "han_all")
SPLITS = {"old": OLD_TEST, "new": NEW_TEST}


def metrics(a):
    t, n, c, h, k, bits, u, ha = a
    return {
        "known_han_top1": 100 * k / h,
        "known_top1": 100 * c / n,
        "bpc": bits / n,
        "coverage": 100 * n / t,
        "unknown_rate": 100 * u / t,
        "all_han_top1": 100 * k / ha,
    }


def arrays(rows):
    groups = {}
    for r in rows:
        groups.setdefault((r["model"], int(r["book"])), []).append([float(r[k]) for k in KEYS])
    return {k: np.array(v) for k, v in groups.items()}


def all_rows():
    rows = read_csv("existing.csv")
    try:
        rows += read_csv("trained.csv")
    except FileNotFoundError:
        pass
    for r in read_csv_path(EXP / "s34" / "fragments.csv"):
        rows.append({k: r[k] for k in r if k != "title"} | {"title": TITLES[int(r["book"])]})
    return rows


def read_csv_path(path):
    import csv
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    rows = all_rows()
    groups = arrays(rows)
    models = list(dict.fromkeys(r["model"] for r in rows))
    # Known positions must coincide across models: same vocabulary.
    for book in OLD_TEST + NEW_TEST:
        ref = groups[("s28_gru10m", book)]
        for m in models:
            a = groups[(m, book)]
            assert len(a) == 128 and (a[:, [0, 1, 3, 6, 7]] == ref[:, [0, 1, 3, 6, 7]]).all(), (m, book)
    summary = []
    for model in models:
        for split, books in SPLITS.items():
            pooled = np.zeros(len(KEYS))
            for book in books:
                a = groups[(model, book)]
                pooled += a.sum(0)
                summary.append(dict(model=model, split=split, book=book, title=TITLES[book],
                                    fragments=len(a), **{k: int(v) for k, v in zip(KEYS, a.sum(0))},
                                    **{k: round(v, 6) for k, v in metrics(a.sum(0)).items()}))
            summary.append(dict(model=model, split=split, book="pooled", title="合并",
                                fragments=128 * len(books),
                                **{k: int(v) for k, v in zip(KEYS, pooled)},
                                **{k: round(v, 6) for k, v in metrics(pooled).items()}))
    write_csv("summary.csv", summary)

    # Best existing CTM: highest old-book known-Han top-1 among archived checkpoints
    # evaluated at one step per character (selection uses old books only).
    archived = [m for m in models if m in ARCHIVED]
    def pooled_metric(m, split, name):
        return [r for r in summary if r["model"] == m and r["split"] == split
                and r["book"] == "pooled"][0][name]
    best = max(archived, key=lambda m: pooled_metric(m, "old", "known_han_top1"))
    trained = [m for m in models if m.startswith("s35_")]

    rng = np.random.default_rng(35)

    def pooled_boot(model, books):
        total = None
        for b in books:
            a = groups[(model, b)]
            ix = rng.integers(128, size=(10000, 128))
            v = np.vstack([a.sum(0), a[ix].sum(1)])
            total = v if total is None else total + v
        return total

    comparisons = []
    for m in models:
        comparisons.append(("new_vs_old", m, "new", m, "old"))
    for split in ("new", "old"):
        for t in trained:
            for ref in (best, "s28_gru10m", "count5"):
                comparisons.append((f"{t}_vs_{ref}", t, split, ref, split))
        for ref in ("s28_gru10m", "count5"):
            comparisons.append((f"{best}_vs_{ref}", best, split, ref, split))
        for m in archived:
            if m != best:
                comparisons.append((f"{m}_vs_{best}", m, split, best, split))
        for t in trained:
            for u in trained:
                if t < u:
                    comparisons.append((f"{t}_vs_{u}", t, split, u, split))

    paired = []
    for label, lm, ls, rm, rs in comparisons:
        left = pooled_boot(lm, SPLITS[ls])
        right = pooled_boot(rm, SPLITS[rs])
        names = list(metrics(left[0]))
        lv = np.array([list(metrics(x).values()) for x in left])
        rv = np.array([list(metrics(x).values()) for x in right])
        for j, name in enumerate(names):
            d = lv[1:, j] - rv[1:, j]
            lo, hi = np.quantile(d, [0.025, 0.975])
            paired.append(dict(comparison=label, left=f"{lm}:{ls}", right=f"{rm}:{rs}",
                               metric=name, left_value=round(lv[0, j], 6),
                               right_value=round(rv[0, j], 6),
                               delta=round(lv[0, j] - rv[0, j], 6),
                               low=round(lo, 6), high=round(hi, 6)))
    write_csv("paired.csv", paired)
    print("best existing CTM:", best)
    for r in summary:
        if r["book"] == "pooled":
            print(r["model"], r["split"], r["known_han_top1"], r["known_top1"], r["bpc"],
                  r["unknown_rate"], r["all_han_top1"])


if __name__ == "__main__":
    main()
