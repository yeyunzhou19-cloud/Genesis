#!/usr/bin/env python3
"""Round4 full-parameter / LoRA SFT entry (GPU-first, Windows-safe).

Forked from round2/training/train_group.py ideas: token or epoch budgets,
completion_only_loss, fairness logging. Removes use_cpu-only assumptions and
resource.ru_maxrss (not portable on Windows).

Modes:
  T3 full fine-tune (default)
  T2 LoRA when --lora-r > 0
  T1 frozen-body lm_head-only is intentionally NOT the default path

Example:
  python train_sft.py --model MODEL_DIR --group A --data group_A.jsonl \
      --out runs/A-s42 --seed 42 --budget-mode tokens --token-budget 145288 \
      --device cuda --dtype bf16 --batch 1 --grad-accum 8
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import time
from pathlib import Path

import torch
from datasets import Dataset
from transformers import AutoModelForCausalLM, AutoTokenizer
from trl import SFTConfig, SFTTrainer


def sha256_file(p: str) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pick_dtype(name: str):
    name = name.lower()
    if name == "bf16":
        return torch.bfloat16
    if name == "fp16":
        return torch.float16
    if name == "fp32":
        return torch.float32
    raise ValueError(name)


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
    ap.add_argument("--batch", type=int, default=1)
    ap.add_argument("--grad-accum", type=int, default=8)
    ap.add_argument("--max-length", type=int, default=512)
    ap.add_argument("--device", choices=["cuda", "cpu"], default="cuda")
    ap.add_argument("--dtype", choices=["bf16", "fp16", "fp32"], default="bf16")
    ap.add_argument("--grad-checkpoint", action="store_true")
    ap.add_argument("--lora-r", type=int, default=0, help=">0 enables LoRA (T2)")
    ap.add_argument("--lora-alpha", type=int, default=16)
    ap.add_argument("--lora-dropout", type=float, default=0.05)
    ap.add_argument("--lora-targets", default="q_proj,v_proj,k_proj,o_proj,gate_proj,up_proj,down_proj")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    if args.device == "cuda" and not torch.cuda.is_available():
        raise SystemExit("CUDA requested but torch.cuda.is_available() is False")

    rows = [json.loads(l) for l in open(args.data, encoding="utf-8")]
    recs = [
        {
            "prompt": [
                {"role": "system", "content": r["system"]},
                {"role": "user", "content": r["input"]},
            ],
            "completion": [{"role": "assistant", "content": r["completion"]}],
        }
        for r in rows
    ]
    ds = Dataset.from_list(recs)

    tok = AutoTokenizer.from_pretrained(args.model, trust_remote_code=True)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token

    dtype = pick_dtype(args.dtype if args.device == "cuda" else "fp32")
    model = AutoModelForCausalLM.from_pretrained(
        args.model,
        dtype=dtype,
        use_kernels=False,
        trust_remote_code=True,
    )
    if args.grad_checkpoint:
        model.gradient_checkpointing_enable()
        model.config.use_cache = False

    peft_config = None
    if args.lora_r > 0:
        from peft import LoraConfig

        peft_config = LoraConfig(
            r=args.lora_r,
            lora_alpha=args.lora_alpha,
            lora_dropout=args.lora_dropout,
            bias="none",
            task_type="CAUSAL_LM",
            target_modules=[t.strip() for t in args.lora_targets.split(",") if t.strip()],
        )

    n_params = sum(p.numel() for p in model.parameters())
    n_trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)

    use_bf16 = args.device == "cuda" and args.dtype == "bf16"
    use_fp16 = args.device == "cuda" and args.dtype == "fp16"

    common = dict(
        output_dir=args.out,
        per_device_train_batch_size=args.batch,
        gradient_accumulation_steps=args.grad_accum,
        learning_rate=args.lr,
        lr_scheduler_type="cosine",
        warmup_steps=5,
        logging_steps=10,
        save_strategy="no",
        seed=args.seed,
        data_seed=args.seed,
        max_length=args.max_length,
        completion_only_loss=True,
        report_to=[],
        bf16=use_bf16,
        fp16=use_fp16,
        use_cpu=(args.device == "cpu"),
    )

    # Probe one epoch token counts with a throwaway trainer.
    probe = SFTTrainer(
        model=model,
        args=SFTConfig(**common, num_train_epochs=1),
        train_dataset=ds,
        processing_class=tok,
        peft_config=peft_config,
    )
    dl = probe.get_train_dataloader()
    nonpad = padded = comp = 0
    for b in dl:
        nonpad += int(b["attention_mask"].sum())
        padded += int(b["attention_mask"].numel())
        if "labels" in b:
            comp += int((b["labels"] != -100).sum())
    steps_per_epoch = len(dl)
    del probe, dl

    if args.budget_mode == "tokens":
        if args.token_budget <= 0:
            raise SystemExit("--token-budget required for tokens mode")
        max_steps = max(1, int(round(args.token_budget / (nonpad / steps_per_epoch))))
        num_epochs = math.ceil(max_steps / steps_per_epoch) + 1
    else:
        max_steps = -1
        num_epochs = args.epochs

    # Reload clean model for actual train (probe may have wrapped it).
    model = AutoModelForCausalLM.from_pretrained(
        args.model,
        dtype=dtype,
        use_kernels=False,
        trust_remote_code=True,
    )
    if args.grad_checkpoint:
        model.gradient_checkpointing_enable()
        model.config.use_cache = False
    if args.lora_r > 0:
        from peft import LoraConfig

        peft_config = LoraConfig(
            r=args.lora_r,
            lora_alpha=args.lora_alpha,
            lora_dropout=args.lora_dropout,
            bias="none",
            task_type="CAUSAL_LM",
            target_modules=[t.strip() for t in args.lora_targets.split(",") if t.strip()],
        )

    if args.device == "cuda":
        torch.cuda.reset_peak_memory_stats()
        torch.cuda.synchronize()

    cfg = SFTConfig(**common, num_train_epochs=num_epochs, max_steps=max_steps)
    trainer = SFTTrainer(
        model=model,
        args=cfg,
        train_dataset=ds,
        processing_class=tok,
        peft_config=peft_config,
    )

    t0 = time.time()
    res = trainer.train()
    if args.device == "cuda":
        torch.cuda.synchronize()
    secs = time.time() - t0
    steps = trainer.state.global_step
    final = os.path.join(args.out, "final")
    trainer.save_model(final)
    tok.save_pretrained(final)

    frac = steps / max(steps_per_epoch, 1)
    peak_vram_mb = None
    if args.device == "cuda":
        peak_vram_mb = round(torch.cuda.max_memory_allocated() / (1024**2), 1)

    n_trainable = sum(p.numel() for p in trainer.model.parameters() if p.requires_grad)
    log = {
        "group": args.group,
        "seed": args.seed,
        "budget_mode": args.budget_mode,
        "token_budget": args.token_budget or None,
        "train_mode": "T2_lora" if args.lora_r > 0 else "T3_full",
        "base_model": args.model,
        "data": os.path.basename(args.data),
        "data_sha256": sha256_file(args.data),
        "rows": len(rows),
        "unique_questions": len({r["sample_id"] for r in rows}),
        "lr": args.lr,
        "batch": args.batch,
        "grad_accum": args.grad_accum,
        "max_length": args.max_length,
        "dtype": args.dtype if args.device == "cuda" else "fp32",
        "device": args.device,
        "grad_checkpoint": bool(args.grad_checkpoint),
        "lora_r": args.lora_r,
        "steps_per_epoch": steps_per_epoch,
        "global_step": steps,
        "epochs_completed_equiv": round(frac, 4),
        "nonpad_tokens_per_epoch": nonpad,
        "completion_tokens_per_epoch": comp,
        "padded_tokens_per_epoch": padded,
        "nonpad_tokens_seen_est": int(round(nonpad * frac)),
        "completion_tokens_seen_est": int(round(comp * frac)),
        "padded_tokens_processed_est": int(round(padded * frac)),
        "train_flops_est_6N_padded_tokens": int(round(6 * n_params * padded * frac)),
        "n_params": n_params,
        "n_trainable": n_trainable,
        "train_loss": res.training_loss,
        "train_seconds": round(secs, 1),
        "peak_vram_mb": peak_vram_mb,
        "gpu_name": torch.cuda.get_device_name(0) if args.device == "cuda" else None,
        "log_history": trainer.state.log_history,
        "final_weight_sha256": {
            f: sha256_file(os.path.join(final, f))
            for f in sorted(os.listdir(final))
            if f.endswith(".safetensors")
        },
        "env": {
            "python": platform.python_version(),
            "torch": torch.__version__,
            "platform": platform.platform(),
        },
    }
    import transformers
    import trl

    log["env"]["transformers"] = transformers.__version__
    log["env"]["trl"] = trl.__version__
    Path(args.out, "train_log.json").write_text(json.dumps(log, indent=1), encoding="utf-8")
    slim = {k: v for k, v in log.items() if k != "log_history"}
    print(json.dumps(slim, ensure_ascii=False))


if __name__ == "__main__":
    main()
