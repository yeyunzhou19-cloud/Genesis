#!/usr/bin/env python3
"""Build the stage-1 results table from evaluation summaries and outputs.

Usage: python summarize_stage1.py --evals <dir with *.summary.json> --out <results.json>
"""
import argparse, json, math, os
from math import comb

RUNS = [
    ("base-smollm2", "SmolLM2-135M-Instruct, untrained"),
    ("teacher-qwen3", "Qwen3-0.6B teacher, untrained"),
    ("s1-teacher-s42", "student trained on verified teacher outputs, seed 42"),
    ("s1-teacher-s43", "student trained on verified teacher outputs, seed 43"),
    ("s1-reference-fixed-s42", "student trained on reference answers, same 767 rows, seed 42"),
    ("s1-reference-fixed-s43", "student trained on reference answers, same 767 rows, seed 43"),
    ("s1-reference-s42", "INVALID control: bug made it train on teacher outputs, seed 42"),
    ("s1-reference-s43", "INVALID control: bug made it train on teacher outputs, seed 43"),
]


def wilson(k, n, z=1.96):
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round((c - h) / d, 4), round((c + h) / d, 4)]


def load(path):
    return {r["sample_id"]: r for r in map(json.loads, open(path))}


def mcnemar(a, b):
    a_only = sum(1 for i in a if a[i]["correct"] and not b[i]["correct"])
    b_only = sum(1 for i in a if b[i]["correct"] and not a[i]["correct"])
    n = a_only + b_only
    k = min(a_only, b_only)
    p = min(1.0, 2 * sum(comb(n, j) for j in range(k + 1)) / 2 ** n) if n else 1.0
    return {"teacher_only_correct": a_only, "reference_only_correct": b_only, "exact_two_sided_p": round(p, 4)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--evals", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    res = {"splits": {}, "paired_teacher_vs_reference": {}, "invalid_control_check": {}}
    for split in ["test", "val"]:
        rows = []
        for key, desc in RUNS:
            p = os.path.join(a.evals, f"{key}-{split}.summary.json")
            if not os.path.exists(p):
                continue
            s = json.load(open(p))
            rows.append({"run": key, "description": desc, "n": s["n"], "correct": s["correct"],
                         "accuracy": s["accuracy"], "wilson95": wilson(s["correct"], s["n"]),
                         "answer_line_rate": s["answer_line_rate"],
                         "by_task_correct": {k: f'{v["correct"]}/{v["n"]}' for k, v in s["by_task"].items()}})
        res["splits"][split] = rows
        res["paired_teacher_vs_reference"][split] = {}
        for seed in ["42", "43"]:
            t = load(os.path.join(a.evals, f"s1-teacher-s{seed}-{split}.outputs.jsonl"))
            r = load(os.path.join(a.evals, f"s1-reference-fixed-s{seed}-{split}.outputs.jsonl"))
            res["paired_teacher_vs_reference"][split][seed] = mcnemar(t, r)
            d = load(os.path.join(a.evals, f"s1-reference-s{seed}-{split}.outputs.jsonl"))
            res["invalid_control_check"][f"{split}-seed{seed}"] = {
                "outputs_identical_to_teacher_run": all(t[i]["output"] == d[i]["output"] for i in t)}
    json.dump(res, open(a.out, "w"), indent=1, ensure_ascii=False)
    for split, rows in res["splits"].items():
        print("==", split)
        for r in rows:
            print(f'  {r["run"]:26s} {r["correct"]:3d}/{r["n"]} {r["accuracy"]:.4f} CI {r["wilson95"]} answer_line {r["answer_line_rate"]} {r["by_task_correct"]}')
    print(json.dumps(res["paired_teacher_vs_reference"]))
    print(json.dumps(res["invalid_control_check"]))


if __name__ == "__main__":
    main()
