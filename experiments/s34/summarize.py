"""Summarise S34 fragment scores by book and split, with paired bootstrap intervals."""

import numpy as np

from .common import NEW_TEST, OLD_TEST, TITLES, read_csv, write_csv

KEYS = ("targets", "known", "correct", "han", "hits", "bits", "unknown", "han_all")
MODELS = ("s28_gru10m", "count5")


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
        key = (r["model"], int(r["book"]))
        groups.setdefault(key, []).append([float(r[k]) for k in KEYS])
    return {k: np.array(v) for k, v in groups.items()}


def main():
    rows = read_csv("fragments.csv")
    groups = arrays(rows)
    summary = []
    splits = {"old": OLD_TEST, "new": NEW_TEST}
    for model in MODELS:
        for split, books in list(splits.items()) + [("all", OLD_TEST + NEW_TEST)]:
            pooled = np.zeros(len(KEYS))
            for book in books:
                a = groups[(model, book)]
                assert len(a) == 128
                pooled += a.sum(0)
                m = metrics(a.sum(0))
                summary.append(dict(model=model, split=split if split != "all" else
                                    ("old" if book in OLD_TEST else "new"),
                                    book=book, title=TITLES[book], fragments=len(a),
                                    **{k: int(v) for k, v in zip(KEYS, a.sum(0))},
                                    **{k: round(v, 6) for k, v in m.items()}))
            if split != "all":
                m = metrics(pooled)
                summary.append(dict(model=model, split=split, book="pooled", title="合并",
                                    fragments=128 * len(books),
                                    **{k: int(v) for k, v in zip(KEYS, pooled)},
                                    **{k: round(v, 6) for k, v in m.items()}))
    # drop duplicate per-book rows created by the "all" pass
    seen, unique = set(), []
    for r in summary:
        key = (r["model"], r["split"], r["book"])
        if key not in seen:
            seen.add(key)
            unique.append(r)
    write_csv("summary.csv", unique)

    rng = np.random.default_rng(34)
    paired = []

    def boot(left, right):
        ix = rng.integers(128, size=(10000, 128))
        return np.vstack([left.sum(0), left[ix].sum(1)]), np.vstack([right.sum(0), right[ix].sum(1)])

    comparisons = []
    for model in MODELS:
        comparisons.append(("new_vs_old", model, "new", model, "old"))
    for split in ("old", "new"):
        comparisons.append(("gru_vs_count", "s28_gru10m", split, "count5", split))
    for label, lm, ls, rm, rs in comparisons:
        parts_l, parts_r = [], []
        books_l = splits[ls]
        books_r = splits[rs]
        if label == "new_vs_old":
            # Compare pooled splits: resample fragments within each book of each split.
            def pooled_boot(model, books):
                total = None
                for b in books:
                    a = groups[(model, b)]
                    ix = rng.integers(128, size=(10000, 128))
                    v = np.vstack([a.sum(0), a[ix].sum(1)])
                    total = v if total is None else total + v
                return total
            left, right = pooled_boot(lm, books_l), pooled_boot(rm, books_r)
            scopes = [("pooled", left, right)]
        else:
            scopes = []
            tl = tr = None
            for bl, br in zip(books_l, books_r):
                left, right = boot(groups[(lm, bl)], groups[(rm, br)])
                scopes.append((str(bl), left, right))
                tl = left if tl is None else tl + left
                tr = right if tr is None else tr + right
            scopes.append(("pooled", tl, tr))
        for scope, left, right in scopes:
            ml = {k: [] for k in metrics(left[0])}
            for name in ml:
                pass
            names = list(metrics(left[0]))
            lv = np.array([list(metrics(x).values()) for x in left])
            rv = np.array([list(metrics(x).values()) for x in right])
            for j, name in enumerate(names):
                d = lv[1:, j] - rv[1:, j]
                lo, hi = np.quantile(d, [0.025, 0.975])
                paired.append(dict(comparison=label, left=f"{lm}:{ls}", right=f"{rm}:{rs}",
                                   scope=scope, metric=name,
                                   left_value=round(lv[0, j], 6), right_value=round(rv[0, j], 6),
                                   delta=round(lv[0, j] - rv[0, j], 6),
                                   low=round(lo, 6), high=round(hi, 6)))
    write_csv("paired.csv", paired)
    for r in unique:
        print(r["model"], r["split"], r["title"], r["known_han_top1"], r["known_top1"], r["bpc"], r["unknown_rate"])


if __name__ == "__main__":
    main()
