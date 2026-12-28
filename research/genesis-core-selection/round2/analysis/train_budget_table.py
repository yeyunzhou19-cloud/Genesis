#!/usr/bin/env python3
"""Token and compute matching table for the round-2 token-budget grid."""
import argparse, glob, json, os, statistics as st

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows = {}
    for p in sorted(glob.glob(os.path.join(a.runs, "r2-tok-*", "train_log.json"))):
        d = json.load(open(p))
        rows.setdefault(d["group"], []).append(d)
    out = {}
    keys = ["rows", "unique_questions", "global_step", "epochs_completed_equiv", "nonpad_tokens_seen_est",
            "completion_tokens_seen_est", "padded_tokens_processed_est", "train_flops_est_6N_padded_tokens",
            "train_seconds", "train_loss", "peak_rss_mb"]
    for g, ds in sorted(rows.items()):
        out[g] = {"seeds": [d["seed"] for d in ds], "budget_mode": ds[0]["budget_mode"], "token_budget": ds[0]["token_budget"]}
        for k in keys:
            v = [d[k] for d in ds]
            out[g][k] = {"per_seed": dict(zip([str(d["seed"]) for d in ds], v)), "mean": round(st.mean(v), 4),
                         "min": min(v), "max": max(v)}
        out[g]["final_weight_sha256"] = {str(d["seed"]): d["final_weight_sha256"] for d in ds}
        out[g]["data_sha256"] = ds[0]["data_sha256"]
    allnp = [d["nonpad_tokens_seen_est"] for ds in rows.values() for d in ds]
    out["_nonpad_range_all_runs"] = [min(allnp), max(allnp)]
    out["_nonpad_spread_pct"] = round(100 * (max(allnp) - min(allnp)) / min(allnp), 3)
    json.dump(out, open(a.out, "w"), indent=1)
    print("nonpad range", out["_nonpad_range_all_runs"], "spread %", out["_nonpad_spread_pct"])
    for g in "ABCDEF":
        o = out[g]
        print(g, "rows", o["rows"]["mean"], "q", o["unique_questions"]["mean"], "steps", o["global_step"]["mean"],
              "epochs", o["epochs_completed_equiv"]["mean"], "nonpad", o["nonpad_tokens_seen_est"]["mean"],
              "completion", o["completion_tokens_seen_est"]["mean"], "padded", round(o["padded_tokens_processed_est"]["mean"]),
              "flops %.3e" % o["train_flops_est_6N_padded_tokens"]["mean"], "sec", round(o["train_seconds"]["mean"], 1),
              "loss", round(o["train_loss"]["mean"], 4))

if __name__ == "__main__":
    main()
