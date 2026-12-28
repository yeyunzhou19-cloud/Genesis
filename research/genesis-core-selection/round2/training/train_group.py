#!/usr/bin/env python3
"""Round-2 unified training entry for groups A-F (CPU, full fine-tuning, TRL SFTTrainer).

Two budget modes:
  tokens : train until the non-padding training tokens seen (prompt + completion, padding excluded)
           reach --token-budget. The last epoch is cut at a step boundary, so the budget is matched
           to within one step.
  epochs : train for --epochs full passes (equal passes over the group's rows).

Records group, seed, rows, optimizer steps, tokens seen, padded tokens processed (compute proxy),
estimated training FLOPs (6 * parameters * padded tokens), wall time and final weight hashes.

Usage:
  python train_group.py --model <dir> --group A --data group_A.jsonl --out <dir> --seed 42 \
      --budget-mode tokens --token-budget 123456
"""
import argparse, hashlib, json, math, os, platform, resource, time
import torch
from datasets import Dataset
from transformers import AutoModelForCausalLM, AutoTokenizer
from trl import SFTConfig, SFTTrainer


def sha256(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--group", required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--budget-mode", choices=["tokens", "epochs"], required=True)
    ap.add_argument("--token-budget", type=int, default=0)
    ap.add_argument("--epochs", type=float, default=2.0)
    ap.add_argument("--lr", type=float, default=5e-5)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--max-length", type=int, default=512)
    ap.add_argument("--threads", type=int, default=4)
    a = ap.parse_args()
    torch.set_num_threads(a.threads)
    rows = [json.loads(l) for l in open(a.data)]
    recs = [{"prompt": [{"role": "system", "content": r["system"]}, {"role": "user", "content": r["input"]}],
             "completion": [{"role": "assistant", "content": r["completion"]}]} for r in rows]
    ds = Dataset.from_list(recs)
    tok = AutoTokenizer.from_pretrained(a.model)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch.float32)
    n_params = sum(p.numel() for p in model.parameters())

    common = dict(output_dir=a.out, per_device_train_batch_size=a.batch, learning_rate=a.lr,
                  lr_scheduler_type="cosine", warmup_steps=5, logging_steps=20, save_strategy="no",
                  seed=a.seed, data_seed=a.seed, max_length=a.max_length, completion_only_loss=True,
                  report_to=[], use_cpu=True, bf16=False, fp16=False)
    # Dry pass: tokenize exactly as the trainer does and measure one epoch.
    probe = SFTTrainer(model=model, args=SFTConfig(**common, num_train_epochs=1), train_dataset=ds, processing_class=tok)
    dl = probe.get_train_dataloader()
    nonpad = padded = comp = 0
    for b in dl:
        nonpad += int(b["attention_mask"].sum())
        padded += int(b["attention_mask"].numel())
        if "labels" in b:
            comp += int((b["labels"] != -100).sum())
    steps_per_epoch = len(dl)
    del probe, dl
    if a.budget_mode == "tokens":
        epochs_equiv = a.token_budget / nonpad
        max_steps = max(1, int(round(a.token_budget / (nonpad / steps_per_epoch))))
        num_epochs = math.ceil(max_steps / steps_per_epoch) + 1
    else:
        max_steps = -1
        num_epochs = a.epochs
        epochs_equiv = a.epochs
    model = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch.float32)
    cfg = SFTConfig(**common, num_train_epochs=num_epochs, max_steps=max_steps)
    trainer = SFTTrainer(model=model, args=cfg, train_dataset=ds, processing_class=tok)
    t0 = time.time()
    res = trainer.train()
    secs = time.time() - t0
    steps = trainer.state.global_step
    final = os.path.join(a.out, "final")
    trainer.save_model(final)
    tok.save_pretrained(final)
    frac = steps / steps_per_epoch
    log = {"group": a.group, "seed": a.seed, "budget_mode": a.budget_mode, "token_budget": a.token_budget or None,
           "base_model": a.model, "data": os.path.basename(a.data), "data_sha256": sha256(a.data),
           "rows": len(rows), "unique_questions": len({r["sample_id"] for r in rows}),
           "lr": a.lr, "batch": a.batch, "max_length": a.max_length, "threads": a.threads,
           "steps_per_epoch": steps_per_epoch, "global_step": steps, "epochs_completed_equiv": round(frac, 4),
           "nonpad_tokens_per_epoch": nonpad, "completion_tokens_per_epoch": comp, "padded_tokens_per_epoch": padded,
           "nonpad_tokens_seen_est": int(round(nonpad * frac)), "completion_tokens_seen_est": int(round(comp * frac)),
           "padded_tokens_processed_est": int(round(padded * frac)),
           "train_flops_est_6N_padded_tokens": int(round(6 * n_params * padded * frac)), "n_params": n_params,
           "train_loss": res.training_loss, "train_seconds": round(secs, 1),
           "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
           "log_history": trainer.state.log_history,
           "final_weight_sha256": {f: sha256(os.path.join(final, f)) for f in sorted(os.listdir(final)) if f.endswith(".safetensors")},
           "env": {"python": platform.python_version(), "torch": torch.__version__, "device": "cpu"}}
    import transformers, trl
    log["env"].update({"transformers": transformers.__version__, "trl": trl.__version__})
    json.dump(log, open(os.path.join(a.out, "train_log.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in log.items() if k != "log_history"}))


if __name__ == "__main__":
    main()
