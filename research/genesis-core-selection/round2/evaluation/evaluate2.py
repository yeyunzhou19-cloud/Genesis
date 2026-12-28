#!/usr/bin/env python3
"""Unified evaluation entry: greedy generation on a task split, programmatic verification.

Same system prompt, same chat formatting, same decoding for every model evaluated here.
Records per-task accuracy, answer-line format rate, generated tokens and wall time.

Usage:
  python evaluate.py --model <dir> --label <name> --inputs <split.inputs.jsonl> --out <prefix> [--limit N]
"""
import argparse, json, os, sys, time, hashlib, platform
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verify2 import verify  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--inputs", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--max-new-tokens", type=int, default=200)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--disable-thinking", action="store_true", help="pass enable_thinking=False (Qwen3 template)")
    a = ap.parse_args()
    torch.set_num_threads(a.threads)
    torch.manual_seed(a.seed)
    tok = AutoTokenizer.from_pretrained(a.model)
    tok.padding_side = "left"
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch.float32).eval()
    rows = [json.loads(l) for l in open(a.inputs)]
    if a.limit:
        rows = rows[:a.limit]
    t0 = time.time()
    outs = []
    gen_tokens = 0
    for i in range(0, len(rows), a.batch):
        chunk = rows[i:i + a.batch]
        prompts = [tok.apply_chat_template([{"role": "system", "content": r["system"]},
                                            {"role": "user", "content": r["input"]}],
                                           tokenize=False, add_generation_prompt=True,
                                           **({"enable_thinking": False} if a.disable_thinking else {})) for r in chunk]
        enc = tok(prompts, return_tensors="pt", padding=True)
        with torch.no_grad():
            g = model.generate(**enc, max_new_tokens=a.max_new_tokens, do_sample=False, pad_token_id=tok.pad_token_id)
        for r, seq in zip(chunk, g):
            new = seq[enc["input_ids"].shape[1]:]
            n_new = int((new != tok.pad_token_id).sum())
            gen_tokens += n_new
            text = tok.decode(new, skip_special_tokens=True).strip()
            v = verify(text, r["reference_answer"], r["task_category"])
            outs.append({"sample_id": r["sample_id"], "task_category": r["task_category"], "output": text,
                         "extracted": v["extracted"], "reference": v["reference"], "correct": v["correct"],
                         "has_answer_line": v["has_answer_line"], "new_tokens": n_new})
    by = {}
    for o in outs:
        d = by.setdefault(o["task_category"], {"n": 0, "correct": 0})
        d["n"] += 1
        d["correct"] += o["correct"]
    for d in by.values():
        d["accuracy"] = round(d["correct"] / d["n"], 4)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out + ".outputs.jsonl", "w") as f:
        for o in outs:
            f.write(json.dumps(o, ensure_ascii=False) + "\n")
    summary = {"label": a.label, "model": a.model, "inputs": os.path.basename(a.inputs),
               "inputs_sha256": hashlib.sha256(open(a.inputs, "rb").read()).hexdigest(),
               "n": len(outs), "correct": sum(o["correct"] for o in outs),
               "accuracy": round(sum(o["correct"] for o in outs) / len(outs), 4),
               "answer_line_rate": round(sum(o["has_answer_line"] for o in outs) / len(outs), 4),
               "by_task": by, "generated_tokens": gen_tokens, "seconds": round(time.time() - t0, 1),
               "decoding": {"do_sample": False, "max_new_tokens": a.max_new_tokens, "chat_template": "model default", "enable_thinking": (False if a.disable_thinking else "template default")},
               "env": {"python": platform.python_version(), "torch": torch.__version__}}
    json.dump(summary, open(a.out + ".summary.json", "w"), indent=1)
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
