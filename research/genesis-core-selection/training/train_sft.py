#!/usr/bin/env python3
"""Stage-1 post-training entry using TRL SFTTrainer (completion-only loss).

Conditions:
  teacher_verified : prompt -> the small teacher's own output, only rows the verifier marked correct
  reference        : prompt -> "Answer: <reference answer>" (programmatic ground truth, no teacher)

Usage:
  python train_sft.py --model <dir> --condition teacher_verified --data <train.teacher.jsonl> \
      --out <dir> --seed 42 --epochs 2
"""
import argparse, hashlib, json, os, platform, time
import torch
from datasets import Dataset
from transformers import AutoModelForCausalLM, AutoTokenizer
from trl import SFTConfig, SFTTrainer


def sha256(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--condition", choices=["teacher_verified", "reference"], required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--epochs", type=float, default=2.0)
    ap.add_argument("--lr", type=float, default=5e-5)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--max-length", type=int, default=512)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--max-steps", type=int, default=-1)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--match-verified", action="store_true",
                    help="reference condition: keep only rows whose teacher output was verified correct (equal sample set)")
    a = ap.parse_args()
    torch.set_num_threads(a.threads)
    rows = [json.loads(l) for l in open(a.data)]
    recs = []
    for r in rows:
        prompt = [{"role": "system", "content": r["system"]}, {"role": "user", "content": r["input"]}]
        # Fixed 2026-12-28: the earlier version used teacher_output whenever --match-verified was set,
        # so the "reference" runs s1-reference-s42/s43 trained on teacher outputs (duplicates of teacher runs).
        if (a.condition == "teacher_verified" or a.match_verified) and r.get("verification_result") != "correct":
            continue
        if a.condition == "teacher_verified":
            completion = r["teacher_output"]
        else:
            completion = "Answer: " + r["reference_answer"]
        recs.append({"prompt": prompt, "completion": [{"role": "assistant", "content": completion}]})
    ds = Dataset.from_list(recs)
    tok = AutoTokenizer.from_pretrained(a.model)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch.float32)
    cfg = SFTConfig(output_dir=a.out, num_train_epochs=a.epochs, per_device_train_batch_size=a.batch,
                    learning_rate=a.lr, lr_scheduler_type="cosine", warmup_steps=5, logging_steps=10,
                    save_strategy="epoch", seed=a.seed, data_seed=a.seed, max_length=a.max_length,
                    completion_only_loss=True, report_to=[], use_cpu=True, max_steps=a.max_steps,
                    bf16=False, fp16=False)
    trainer = SFTTrainer(model=model, args=cfg, train_dataset=ds, processing_class=tok)
    t0 = time.time()
    res = trainer.train(resume_from_checkpoint=True if a.resume else None)
    secs = time.time() - t0
    final = os.path.join(a.out, "final")
    trainer.save_model(final)
    tok.save_pretrained(final)
    import resource
    log = {"condition": a.condition, "base_model": a.model, "data": os.path.basename(a.data), "data_sha256": sha256(a.data),
           "train_rows_available": len(rows), "train_rows_used": len(recs), "match_verified": a.match_verified, "seed": a.seed, "epochs": a.epochs,
           "lr": a.lr, "batch": a.batch, "max_length": a.max_length, "global_step": trainer.state.global_step,
           "train_loss": res.training_loss, "train_seconds": round(secs, 1),
           "tokens_seen": getattr(trainer.state, "num_input_tokens_seen", None),
           "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
           "log_history": trainer.state.log_history,
           "final_dir": final,
           "final_weight_sha256": {f: sha256(os.path.join(final, f)) for f in sorted(os.listdir(final)) if f.endswith(".safetensors")},
           "env": {"python": platform.python_version(), "torch": torch.__version__, "device": "cpu"}}
    import transformers, trl
    log["env"]["transformers"] = transformers.__version__
    log["env"]["trl"] = trl.__version__
    # Count non-padding training tokens actually seen (prompt + completion), epochs included.
    try:
        dl = trainer.get_train_dataloader()
        tok_count = 0
        for b in dl:
            tok_count += int(b["attention_mask"].sum())
        steps_per_epoch = len(dl)
        log["tokens_seen_nonpad_per_epoch"] = tok_count
        log["tokens_seen_nonpad_total_estimate"] = int(round(tok_count * a.epochs))
    except Exception as e:  # record, do not fail the run
        log["tokens_seen_error"] = repr(e)
    json.dump(log, open(os.path.join(a.out, "train_log.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in log.items() if k != "log_history"}))


if __name__ == "__main__":
    main()
