#!/usr/bin/env python3
"""Round4 free-generation eval with strict + content scores.

Reuses verify2.verify / verify_content. Records VRAM and tokens/sec.
"""
from __future__ import annotations

import argparse
import json
import time
from collections import defaultdict
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from verify2 import verify, verify_content


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--data", required=True, help="jsonl with system,input,reference_answer,task_category")
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-new-tokens", type=int, default=256)
    ap.add_argument("--device", choices=["cuda", "cpu"], default="cuda")
    ap.add_argument("--dtype", choices=["bf16", "fp16", "fp32"], default="bf16")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    rows = [json.loads(l) for l in open(args.data, encoding="utf-8")]
    if args.limit:
        rows = rows[: args.limit]

    dtype = {"bf16": torch.bfloat16, "fp16": torch.float16, "fp32": torch.float32}[
        args.dtype if args.device == "cuda" else "fp32"
    ]
    tok = AutoTokenizer.from_pretrained(args.model, trust_remote_code=True)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        args.model, dtype=dtype, use_kernels=False, trust_remote_code=True
    )
    if args.device == "cuda":
        model.to("cuda")
        torch.cuda.reset_peak_memory_stats()
    model.eval()

    strict_ok = content_ok = invalid = 0
    gen_tokens = 0
    by = defaultdict(lambda: [0, 0, 0])  # strict, content, n
    details = []
    t0 = time.time()
    with torch.inference_mode():
        for i, r in enumerate(rows):
            chat = [
                {"role": "system", "content": r["system"]},
                {"role": "user", "content": r["input"]},
            ]
            prompt = tok.apply_chat_template(chat, tokenize=False, add_generation_prompt=True)
            x = tok(prompt, return_tensors="pt")
            if args.device == "cuda":
                x = {k: v.to("cuda") for k, v in x.items()}
            out = model.generate(
                **x,
                do_sample=False,
                max_new_tokens=args.max_new_tokens,
                pad_token_id=tok.pad_token_id,
            )
            new_ids = out[0, x["input_ids"].shape[1] :]
            gen_tokens += int(new_ids.numel())
            text = tok.decode(new_ids, skip_special_tokens=True)
            task = r["task_category"]
            ref = r["reference_answer"]
            s = verify(text, ref, task)
            c = verify_content(text, ref, task)
            strict_ok += int(s["correct"])
            content_ok += int(c["correct"])
            if not text.strip():
                invalid += 1
            key = r.get("test_subset", task)
            cell = by[key]
            cell[0] += int(s["correct"])
            cell[1] += int(c["correct"])
            cell[2] += 1
            details.append(
                {
                    "sample_id": r.get("sample_id"),
                    "task_category": task,
                    "test_subset": key,
                    "strict": s["correct"],
                    "content": c["correct"],
                    "output": text,
                }
            )
            if (i + 1) % 50 == 0:
                print(i + 1, strict_ok, content_ok, flush=True)

    secs = time.time() - t0
    peak = torch.cuda.max_memory_allocated() / 1024**2 if args.device == "cuda" else None
    report = {
        "model": args.model,
        "data": args.data,
        "n": len(rows),
        "strict_correct": strict_ok,
        "content_correct": content_ok,
        "strict_acc": strict_ok / max(len(rows), 1),
        "content_acc": content_ok / max(len(rows), 1),
        "invalid_empty": invalid,
        "gen_tokens": gen_tokens,
        "seconds": round(secs, 2),
        "tokens_per_sec": round(gen_tokens / secs, 2) if secs else None,
        "peak_vram_mb": round(peak, 1) if peak is not None else None,
        "subgroups": {
            k: {"strict": v[0], "content": v[1], "n": v[2]} for k, v in sorted(by.items())
        },
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps({"summary": report, "details": details}, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
