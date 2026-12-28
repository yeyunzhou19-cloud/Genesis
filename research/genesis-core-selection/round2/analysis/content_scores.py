#!/usr/bin/env python3
"""Diagnostic re-score of round-2 evaluations with the content check (verify_content).

The primary score (evaluate2.py -> verify2.verify) requires an 'Answer:' line, as the system prompt asks.
Teacher 2 (Qwen2.5-0.5B-Instruct) usually answers without that line, and students trained on its outputs
sometimes do the same, so a correct answer can be scored wrong on format. This script reports, per run,
the strict score, the content score (final answer read from the last 'Answer:' or else the last non-empty line),
and the number of outputs without an 'Answer:' line. It does not replace the primary score.
"""
import argparse, glob, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.environ.get("R2_EVAL_DIR", "/workspace/genesis/research/genesis-core-selection/round2/evaluation"))
from verify2 import verify_content  # noqa: E402

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--evals", required=True)
    ap.add_argument("--inputs", required=True)
    ap.add_argument("--tag", default="tok")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    sub = {json.loads(l)["sample_id"]: json.loads(l).get("test_subset") for l in open(a.inputs)}
    res = {}
    for p in sorted(glob.glob(os.path.join(a.evals, f"r2-{a.tag}-*-*-*.outputs.jsonl"))):
        m = re.search(rf"r2-{a.tag}-(\w)-s(\d+)-(test|validation)\.outputs", p)
        g, s, split = m.groups()
        outs = [json.loads(l) for l in open(p)]
        row = {"n": len(outs), "strict_correct": sum(o["correct"] for o in outs),
               "content_correct": sum(verify_content(o["output"], o["reference"], o["task_category"])["correct"] for o in outs),
               "no_answer_line": sum(not o["has_answer_line"] for o in outs)}
        if split == "test":
            ss = {}
            for o in outs:
                d = ss.setdefault(sub[o["sample_id"]], [0, 0, 0])
                d[0] += 1; d[1] += o["correct"]
                d[2] += verify_content(o["output"], o["reference"], o["task_category"])["correct"]
            row["by_subset"] = {k: {"n": v[0], "strict": v[1], "content": v[2]} for k, v in ss.items()}
        res.setdefault(g, {}).setdefault(s, {})[split] = row
    json.dump(res, open(a.out, "w"), indent=1)
    for g in sorted(res):
        for s in sorted(res[g], key=int):
            t = res[g][s].get("test", {}); v = res[g][s].get("validation", {})
            print(g, s, "test strict", t.get("strict_correct"), "content", t.get("content_correct"), "nolabel", t.get("no_answer_line"),
                  "| val strict", v.get("strict_correct"), "content", v.get("content_correct"))

if __name__ == "__main__":
    main()
