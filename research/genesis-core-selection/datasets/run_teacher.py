#!/usr/bin/env python3
"""Generate teacher outputs for a split with a local open-weight teacher and verify them.

Greedy decoding, thinking disabled for Qwen3 (enable_thinking=False), fixed seed.
Only the teacher's visible final text is kept; no hidden reasoning is requested.

Usage:
  python run_teacher.py --model <dir> --model-id Qwen/Qwen3-0.6B --revision <sha> \
      --inputs train.inputs.jsonl --out train.teacher.jsonl --batch 16
"""
import argparse, json, os, sys, time, hashlib
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "evaluation"))
from verify import verify  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--model-id", required=True)
    ap.add_argument("--revision", required=True)
    ap.add_argument("--inputs", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--max-new-tokens", type=int, default=256)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--threads", type=int, default=8)
    a = ap.parse_args()
    torch.set_num_threads(a.threads)
    torch.manual_seed(a.seed)
    tok = AutoTokenizer.from_pretrained(a.model)
    tok.padding_side = "left"
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch.float32).eval()
    rows = [json.loads(l) for l in open(a.inputs)]
    t0 = time.time()
    gen_tokens = 0
    out = open(a.out, "w")
    for i in range(0, len(rows), a.batch):
        chunk = rows[i:i + a.batch]
        prompts = []
        for r in chunk:
            msgs = [{"role": "system", "content": r["system"]}, {"role": "user", "content": r["input"]}]
            kw = {}
            if "qwen3" in a.model_id.lower():
                kw["enable_thinking"] = False
            prompts.append(tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, **kw))
        enc = tok(prompts, return_tensors="pt", padding=True)
        with torch.no_grad():
            g = model.generate(**enc, max_new_tokens=a.max_new_tokens, do_sample=False, pad_token_id=tok.pad_token_id)
        for r, seq in zip(chunk, g):
            new = seq[enc["input_ids"].shape[1]:]
            gen_tokens += int((new != tok.pad_token_id).sum())
            text = tok.decode(new, skip_special_tokens=True).strip()
            v = verify(text, r["reference_answer"], r["task_category"])
            r = dict(r)
            r["teacher_output"] = text
            r["teacher_model"] = a.model_id
            r["teacher_revision"] = a.revision
            r["verification_result"] = "correct" if v["correct"] else ("wrong" if v["has_answer_line"] else "no_answer_line")
            r["quality_score"] = 1.0 if v["correct"] else 0.0
            out.write(json.dumps(r, ensure_ascii=False) + "\n")
        out.flush()
        print(f"{min(i + a.batch, len(rows))}/{len(rows)} elapsed {time.time() - t0:.0f}s", flush=True)
    out.close()
    res = [json.loads(l) for l in open(a.out)]
    by = {}
    for r in res:
        d = by.setdefault(r["task_category"], {"n": 0, "correct": 0})
        d["n"] += 1
        d["correct"] += r["verification_result"] == "correct"
    summary = {"teacher": a.model_id, "revision": a.revision, "inputs": os.path.basename(a.inputs),
               "n": len(res), "correct": sum(r["verification_result"] == "correct" for r in res),
               "by_task": by, "generated_tokens": gen_tokens, "seconds": round(time.time() - t0, 1),
               "decoding": {"do_sample": False, "max_new_tokens": a.max_new_tokens},
               "sha256": hashlib.sha256(open(a.out, "rb").read()).hexdigest()}
    json.dump(summary, open(a.out + ".summary.json", "w"), indent=1)
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
