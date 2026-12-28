#!/usr/bin/env python3
"""Paired seed statistics on the diagnostic content score (verify_content), mirroring summarize_round2.py."""
import argparse, glob, json, os, random, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
R2 = "/workspace/genesis/research/genesis-core-selection/round2/evaluation"
sys.path.insert(0, R2)
from verify2 import verify_content  # noqa
from summarize_round2 import paired  # noqa

ap = argparse.ArgumentParser()
ap.add_argument("--evals", required=True)
ap.add_argument("--inputs", required=True)
ap.add_argument("--out", required=True)
a = ap.parse_args()
sub = {json.loads(l)["sample_id"]: json.loads(l).get("test_subset") for l in open(a.inputs)}
corr = {}
for p in sorted(glob.glob(os.path.join(a.evals, "r2-tok-*-*-*.outputs.jsonl"))):
    g, s, split = re.search(r"r2-tok-(\w)-s(\d+)-(test|validation)\.outputs", p).groups()
    outs = [json.loads(l) for l in open(p)]
    corr[(g, int(s), split)] = {o["sample_id"]: bool(verify_content(o["output"], o["reference"], o["task_category"])["correct"]) for o in outs}
res = {}
for split in ["test", "validation"]:
    seeds = None
    for g in "ABCDEF":
        ss = {s for (gg, s, sp) in corr if gg == g and sp == split}
        seeds = ss if seeds is None else seeds & ss
    seeds = sorted(seeds)
    acc = {g: [sum(corr[(g, s, split)].values()) / len(corr[(g, s, split)]) for s in seeds] for g in "ABCDEF"}
    rng = random.Random(20261228)
    out = {"seeds": seeds, "per_seed_correct": {g: {str(s): sum(corr[(g, s, split)].values()) for s in seeds} for g in "ABCDEF"},
           "mean_accuracy": {g: round(sum(v) / len(v), 4) for g, v in acc.items()}, "comparisons": {}}
    for x, y in [("B","A"),("C","A"),("D","A"),("E","A"),("F","A"),("C","B"),("C","F"),("D","F"),("E","F"),("D","C"),("E","D"),("E","C"),("F","B"),("D","B"),("E","B")]:
        out["comparisons"][f"{x}-{y}"] = paired(acc[x], acc[y], rng)
    if split == "test":
        out["subset_mean_accuracy"] = {}
        for g in "ABCDEF":
            d = {}
            for s in seeds:
                c = corr[(g, s, split)]
                for k in set(sub.values()):
                    ids = [i for i in c if sub[i] == k]
                    d.setdefault(k, []).append(sum(c[i] for i in ids) / len(ids))
            out["subset_mean_accuracy"][g] = {k: round(sum(v) / len(v), 4) for k, v in d.items()}
    res[split] = out
json.dump(res, open(a.out, "w"), indent=1)
for split in res:
    o = res[split]
    print(split, o["seeds"], o["mean_accuracy"])
    for k, c in o["comparisons"].items():
        print("  ", k, c.get("mean_diff_points"), c.get("ci95_t_points"), "p_t", c.get("p_paired_t"), "p_perm", c.get("p_signflip_exact"))
