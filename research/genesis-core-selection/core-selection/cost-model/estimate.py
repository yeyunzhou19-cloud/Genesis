#!/usr/bin/env python3
"""成本估算器：所有输出带假设与 evidence_label=理论估算。"""
from __future__ import annotations
import argparse
import json

INTENSITY = {
    "low": {"req": 3, "inp": 800, "out": 400, "tools": 0.5, "agent": 0.1, "peak": 3, "util": 0.5, "cache": 0.2, "redundancy": 0.3},
    "medium": {"req": 10, "inp": 1500, "out": 800, "tools": 2, "agent": 0.25, "peak": 4, "util": 0.55, "cache": 0.15, "redundancy": 0.4},
    "high": {"req": 40, "inp": 3000, "out": 1500, "tools": 5, "agent": 0.4, "peak": 5, "util": 0.6, "cache": 0.1, "redundancy": 0.5},
}

# placeholder throughput and rental — NOT measured
MODELS = {
    "A": {"tok_s": 40, "cny_per_hour": 1.98, "gpu": "4090-24G"},
    "B": {"tok_s": 35, "cny_per_hour": 11.40, "gpu": "A100-80G"},
    "C": {"tok_s": 50, "cny_per_hour": 11.40, "gpu": "A100-80G"},
    "D": {"tok_s": 35, "cny_per_hour": 11.40, "gpu": "A100-80G"},
    "E": {"tok_s": 80, "cny_per_hour": 1.98, "gpu": "4090-24G"},
}


def estimate(users: int, intensity: str, model: str) -> dict:
    it = INTENSITY[intensity]
    m = MODELS[model]
    daily_req = users * it["req"]
    tokens_per_req = it["inp"] + it["out"]
    daily_tokens = daily_req * tokens_per_req * (1 - it["cache"])
    daily_out = daily_req * it["out"] * (1 - it["cache"])
    effective_tok_s = m["tok_s"] * it["util"]
    gpu_seconds = (daily_out / effective_tok_s) * (1 + it["redundancy"]) if effective_tok_s else None
    gpu_hours = gpu_seconds / 3600 if gpu_seconds else None
    # naive concurrency GPU count from peak
    avg_qps = daily_req / 86400
    peak_qps = avg_qps * it["peak"]
    # rough: each GPU handles effective_tok_s / out_tokens per sec requests
    req_per_s_per_gpu = effective_tok_s / max(it["out"], 1)
    gpus_needed = max(1, int((peak_qps / req_per_s_per_gpu) + 0.999))
    monthly_gpu_cost = gpus_needed * 24 * 30 * m["cny_per_hour"]  # always-on assumption (worst-ish)
    monthly_tokens = daily_tokens * 30
    return {
        "users": users,
        "intensity": intensity,
        "model": model,
        "assumptions": {"intensity": it, "model": m, "billing": "always-on GPU count from peak QPS (conservative)"},
        "daily_requests": daily_req,
        "daily_tokens": daily_tokens,
        "gpus_needed_peak": gpus_needed,
        "monthly_gpu_cost_cny": round(monthly_gpu_cost, 2),
        "cny_per_million_tokens": round(monthly_gpu_cost / (monthly_tokens / 1e6), 4) if monthly_tokens else None,
        "cny_per_active_user_month": round(monthly_gpu_cost / users, 4),
        "cny_per_request": round(monthly_gpu_cost / (daily_req * 30), 6),
        "evidence_label": "理论估算",
        "warning": "吞吐与利用率未实测；禁止当作生产报价",
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--users", type=int, nargs="+", default=[100, 1000, 10000, 100000])
    ap.add_argument("--models", nargs="+", default=["A", "B", "C", "D", "E"])
    args = ap.parse_args()
    rows = []
    for u in args.users:
        for inten in ("low", "medium", "high"):
            for m in args.models:
                rows.append(estimate(u, inten, m))
    print(json.dumps(rows, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
