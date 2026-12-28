#!/usr/bin/env python3
"""Round-2 subset and per-task analysis, plus paired seed statistics on content scores.

Reads the evaluation outputs of the 30 token-matched runs and writes subset_stats.json.
Paired statistics reuse summarize_round2.paired (paired t, exact sign-flip, bootstrap CI).
"""
import argparse, json, os, sys, statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "evaluation"))
from verify2 import verify_content  # noqa: E402
from summarize_round2 import paired  # noqa: E402
import random

GROUPS = list("ABCDEF")
SEEDS = [42, 43, 44, 45, 46]
PAIRS = [("B", "A"), ("C", "A"), ("D", "A"), ("E", "A"), ("F", "A"), ("C", "B"), ("D", "B"),
         ("D", "C"), ("E", "D"), ("E", "B"), ("E", "F"), ("F", "B"), ("C", "F"), ("D", "F")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--evals", required=True)
    ap.add_argument("--test-inputs", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    meta = {json.loads(l)["sample_id"]: json.loads(l) for l in open(a.test_inputs)}
    res = {"test_subsets": {}, "test_tasks": {}, "content_paired": {}, "strict_subset_paired": {}}
    acc = {}  # (g, seed, subset, scoring) -> accuracy
    for g in GROUPS:
        for s in SEEDS:
            outs = [json.loads(l) for l in open(os.path.join(a.evals, f"r2-tok-{g}-s{s}-test.outputs.jsonl"))]
            c = {}
            for o in outs:
                m = meta[o["sample_id"]]
                cc = verify_content(o["output"], o["reference"], o["task_category"])["correct"]
                for key in [("subset", m["test_subset"]), ("task", m["task_category"]), ("subset", "all")]:
                    d = c.setdefault(key, [0, 0, 0])
                    d[0] += 1; d[1] += bool(o["correct"]); d[2] += bool(cc)
            for (kind, k), (n, sc, cc) in c.items():
                acc[(g, s, kind, k, "strict")] = sc / n
                acc[(g, s, kind, k, "content")] = cc / n
                tgt = res["test_subsets"] if kind == "subset" else res["test_tasks"]
                tgt.setdefault(g, {}).setdefault(k, {"n": n, "strict": {}, "content": {}})
                tgt[g][k]["strict"][str(s)] = sc
                tgt[g][k]["content"][str(s)] = cc
    for tgt in (res["test_subsets"], res["test_tasks"]):
        for g in tgt:
            for k in tgt[g]:
                n = tgt[g][k]["n"]
                for scoring in ("strict", "content"):
                    v = list(tgt[g][k][scoring].values())
                    tgt[g][k][scoring + "_mean_acc"] = round(st.mean(v) / n, 4)
                    tgt[g][k][scoring + "_sd_points"] = round(100 * st.stdev(v) / n, 2)
    rng = random.Random(20261228)
    for scoring in ("strict", "content"):
        res["strict_subset_paired"][scoring] = {}
        for subset in ("stage1_195", "same_family_more", "new_family"):
            res["strict_subset_paired"][scoring][subset] = {}
            for x, y in PAIRS:
                xs = [acc[(x, s, "subset", subset, scoring)] for s in SEEDS]
                ys = [acc[(y, s, "subset", subset, scoring)] for s in SEEDS]
                p = paired(xs, ys, rng)
                p.pop("mcnemar_per_seed", None)
                res["strict_subset_paired"][scoring][subset][f"{x}-{y}"] = p
    for split in ("test", "validation"):
        res["content_paired"][split] = {}
        cs = {}
        for g in GROUPS:
            for s in SEEDS:
                outs = [json.loads(l) for l in open(os.path.join(a.evals, f"r2-tok-{g}-s{s}-{split}.outputs.jsonl"))]
                cs[(g, s)] = sum(verify_content(o["output"], o["reference"], o["task_category"])["correct"] for o in outs) / len(outs)
        for x, y in PAIRS:
            res["content_paired"][split][f"{x}-{y}"] = paired([cs[(x, s)] for s in SEEDS], [cs[(y, s)] for s in SEEDS], rng)
        res["content_paired"][split]["mean_accuracy"] = {g: round(st.mean(cs[(g, s)] for s in SEEDS), 4) for g in GROUPS}
    json.dump(res, open(a.out, "w"), indent=1)
    for scoring in ("strict", "content"):
        for subset in ("stage1_195", "same_family_more", "new_family"):
            print(scoring, subset)
            for k, p in res["strict_subset_paired"][scoring][subset].items():
                print("  ", k, p["diffs_points"], p["mean_diff_points"], p["ci95_t_points"], p["p_paired_t"], p["p_signflip_exact"])


if __name__ == "__main__":
    main()
