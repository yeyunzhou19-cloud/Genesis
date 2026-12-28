#!/usr/bin/env python3
"""Summarize round-2 A-F results: per-seed scores, token/compute matching, paired statistics.

Statistics (no scipy): paired t-test across seeds on accuracy differences, exact sign-flip
permutation p-value, bootstrap 95% CI over seeds, and per-seed McNemar exact test on test items.
"""
import argparse, glob, itertools, json, math, os, random
from math import comb

GROUPS = list("ABCDEF")


def t_sf_two_sided(t, df):
    # two-sided p from Student t via regularized incomplete beta
    x = df / (df + t * t)
    return betainc(df / 2, 0.5, x)


def betainc(a, b, x):
    if x <= 0: return 0.0
    if x >= 1: return 1.0
    lbeta = math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)
    front = math.exp(math.log(x) * a + math.log(1 - x) * b - lbeta) / a
    # continued fraction (Lentz)
    f, c, d = 1.0, 1.0, 0.0
    for i in range(0, 300):
        m = i // 2
        if i == 0: num = 1.0
        elif i % 2 == 0: num = m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m))
        else: num = -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1))
        d = 1.0 + num * d
        d = 1e-30 if abs(d) < 1e-30 else d
        d = 1.0 / d
        c = 1.0 + num / c
        c = 1e-30 if abs(c) < 1e-30 else c
        f *= c * d
        if abs(1 - c * d) < 1e-12: break
    res = front * (f - 1)
    if x < (a + 1) / (a + b + 2):
        return res
    return 1 - math.exp(math.log(1 - x) * b + math.log(x) * a - lbeta) / b * _cf(b, a, 1 - x)


def _cf(a, b, x):
    f, c, d = 1.0, 1.0, 0.0
    for i in range(0, 300):
        m = i // 2
        if i == 0: num = 1.0
        elif i % 2 == 0: num = m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m))
        else: num = -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1))
        d = 1.0 + num * d
        d = 1e-30 if abs(d) < 1e-30 else d
        d = 1.0 / d
        c = 1.0 + num / c
        c = 1e-30 if abs(c) < 1e-30 else c
        f *= c * d
        if abs(1 - c * d) < 1e-12: break
    return f - 1


def mcnemar_exact(b, c):
    n = b + c
    if n == 0: return 1.0
    k = min(b, c)
    p = sum(comb(n, i) for i in range(0, k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def paired(x, y, rng):
    d = [a - b for a, b in zip(x, y)]
    n = len(d)
    mean = sum(d) / n
    if n < 2:
        return {"n_seeds": n, "mean_diff": mean}
    sd = math.sqrt(sum((v - mean) ** 2 for v in d) / (n - 1))
    t = mean / (sd / math.sqrt(n)) if sd > 0 else (0.0 if mean == 0 else math.inf)
    p_t = t_sf_two_sided(abs(t), n - 1) if math.isfinite(t) else 0.0
    # exact sign flip
    obs = abs(sum(d))
    cnt = 0
    for signs in itertools.product([1, -1], repeat=n):
        if abs(sum(s * v for s, v in zip(signs, d))) >= obs - 1e-12:
            cnt += 1
    p_perm = cnt / 2 ** n
    boots = []
    for _ in range(10000):
        s = [d[rng.randrange(n)] for _ in range(n)]
        boots.append(sum(s) / n)
    boots.sort()
    # t critical approx via search
    lo, hi = 0.0, 100.0
    for _ in range(100):
        mid = (lo + hi) / 2
        if t_sf_two_sided(mid, n - 1) > 0.05: lo = mid
        else: hi = mid
    tc = (lo + hi) / 2
    half = tc * sd / math.sqrt(n)
    return {"n_seeds": n, "diffs_points": [round(100 * v, 2) for v in d], "mean_diff_points": round(100 * mean, 2),
            "sd_diff_points": round(100 * sd, 2), "t": round(t, 3) if math.isfinite(t) else None,
            "p_paired_t": round(p_t, 4), "p_signflip_exact": round(p_perm, 4),
            "ci95_t_points": [round(100 * (mean - half), 2), round(100 * (mean + half), 2)],
            "ci95_bootstrap_points": [round(100 * boots[250], 2), round(100 * boots[9750], 2)]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", required=True)
    ap.add_argument("--evals", required=True)
    ap.add_argument("--inputs", required=True, help="test.inputs.jsonl with test_subset")
    ap.add_argument("--tag", default="tok")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    subset = {json.loads(l)["sample_id"]: json.loads(l).get("test_subset") for l in open(a.inputs)}
    res = {"tag": a.tag, "groups": {}, "missing": []}
    correct = {}  # (g, seed, split) -> {sid: bool}
    for g in GROUPS:
        res["groups"][g] = {}
        for tl in sorted(glob.glob(os.path.join(a.runs, f"r2-{a.tag}-{g}-s*", "train_log.json"))):
            log = json.load(open(tl))
            s = log["seed"]
            row = {k: log.get(k) for k in ["rows", "unique_questions", "global_step", "epochs_completed_equiv",
                                           "nonpad_tokens_seen_est", "completion_tokens_seen_est",
                                           "padded_tokens_processed_est", "train_flops_est_6N_padded_tokens",
                                           "train_seconds", "train_loss", "peak_rss_mb"]}
            for split in ["test", "validation"]:
                p = os.path.join(a.evals, f"r2-{a.tag}-{g}-s{s}-{split}.summary.json")
                if not os.path.exists(p):
                    res["missing"].append(f"{g}-s{s}-{split}")
                    continue
                sm = json.load(open(p))
                outs = [json.loads(l) for l in open(p.replace(".summary.json", ".outputs.jsonl"))]
                correct[(g, s, split)] = {o["sample_id"]: bool(o["correct"]) for o in outs}
                row[split] = {"n": sm["n"], "correct": sm["correct"], "accuracy": sm["accuracy"],
                              "answer_line_rate": sm["answer_line_rate"],
                              "by_task": {k: f"{v['correct']}/{v['n']}" for k, v in sm["by_task"].items()}}
                if split == "test":
                    sub = {}
                    for o in outs:
                        d = sub.setdefault(subset.get(o["sample_id"], "?"), [0, 0])
                        d[0] += 1; d[1] += o["correct"]
                    row[split]["by_subset"] = {k: f"{v[1]}/{v[0]}" for k, v in sub.items()}
                    row[split]["subset_acc"] = {k: v[1] / v[0] for k, v in sub.items()}
            res["groups"][g][str(s)] = row
    rng = random.Random(20261228)
    for split in ["test", "validation"]:
        seeds_common = None
        for g in GROUPS:
            ss = {s for (gg, s, sp) in correct if gg == g and sp == split}
            seeds_common = ss if seeds_common is None else seeds_common & ss
        seeds = sorted(seeds_common or [])
        summ = {"seeds_common": seeds, "mean_accuracy": {}, "sd_accuracy": {}, "comparisons": {}}
        acc = {}
        for g in GROUPS:
            vals = []
            for s in seeds:
                c = correct[(g, s, split)]
                vals.append(sum(c.values()) / len(c))
            acc[g] = vals
            if vals:
                m = sum(vals) / len(vals)
                summ["mean_accuracy"][g] = round(m, 4)
                summ["sd_accuracy"][g] = round(math.sqrt(sum((v - m) ** 2 for v in vals) / (len(vals) - 1)), 4) if len(vals) > 1 else None
        pairs = [("B", "A"), ("C", "A"), ("D", "A"), ("E", "A"), ("F", "A"), ("C", "B"), ("C", "F"), ("D", "F"),
                 ("E", "F"), ("D", "C"), ("E", "D"), ("E", "C"), ("F", "B")]
        for x, y in pairs:
            if not seeds: continue
            cmp = paired(acc[x], acc[y], rng)
            mc = []
            if split == "test":
                for s in seeds:
                    cx, cy = correct[(x, s, split)], correct[(y, s, split)]
                    b = sum(cx[k] and not cy[k] for k in cx)
                    c = sum(cy[k] and not cx[k] for k in cx)
                    mc.append({"seed": s, f"only_{x}": b, f"only_{y}": c, "p_mcnemar": round(mcnemar_exact(b, c), 4)})
            cmp["mcnemar_per_seed"] = mc
            summ["comparisons"][f"{x}-{y}"] = cmp
        # subset means
        if split == "test":
            summ["subset_mean_accuracy"] = {}
            for g in GROUPS:
                subs = {}
                for s in seeds:
                    for k, v in res["groups"][g][str(s)]["test"]["subset_acc"].items():
                        subs.setdefault(k, []).append(v)
                summ["subset_mean_accuracy"][g] = {k: round(sum(v) / len(v), 4) for k, v in subs.items()}
        res[f"summary_{split}"] = summ
    json.dump(res, open(a.out, "w"), indent=1)
    for split in ["test", "validation"]:
        s = res[f"summary_{split}"]
        print(split, "seeds", s["seeds_common"], "mean", s["mean_accuracy"], "sd", s["sd_accuracy"])
        for k, c in s["comparisons"].items():
            print("  ", k, "diff", c.get("mean_diff_points"), "CI", c.get("ci95_t_points"), "p_t", c.get("p_paired_t"), "p_perm", c.get("p_signflip_exact"))
    print("missing", res["missing"])


if __name__ == "__main__":
    main()
