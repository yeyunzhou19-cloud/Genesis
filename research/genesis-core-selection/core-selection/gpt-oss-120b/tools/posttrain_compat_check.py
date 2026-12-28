#!/usr/bin/env python3
"""Post-training compatibility preparation checks (P0-09).

Does NOT start training. Does NOT overwrite base weights.
Records MoE / MXFP4 / Harmony / PEFT checklist for GPT-OSS-120B.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

PINNED = {
    "model_id": "openai/gpt-oss-120b",
    "revision": "b5c939de8f754692c1647ca79fbf85e8c1e70f8a",
}

CHECKLIST = [
    {
        "id": "keep_base_readonly",
        "requirement": "Original weights remain read-only; adapters saved beside, never merged in-place by default",
        "status": "policy_ready",
        "evidence_label": "静态代码审计",
    },
    {
        "id": "harmony_format",
        "requirement": "Train/eval data rendered with Harmony or official chat_template; do not strip reasoning protocol blindly",
        "status": "needs_gpu_validation",
        "evidence_label": "厂商公开数据",
        "refs": ["openai/harmony", "HF chat_template.jinja"],
    },
    {
        "id": "moe_experts_router",
        "requirement": "Confirm LoRA target modules on GptOss attention/MLP/expert layers; router training policy explicit",
        "status": "needs_gpu_validation",
        "evidence_label": "尚未验证",
        "refs": [
            "transformers/.../modeling_gpt_oss.py",
            "vllm/model_executor/models/gpt_oss.py",
        ],
    },
    {
        "id": "mxfp4",
        "requirement": "Decide train dtype path: dequant to bf16/fp16 for LoRA vs native MXFP4 constraints",
        "status": "needs_gpu_validation",
        "evidence_label": "尚未验证",
    },
    {
        "id": "peft_lora_first",
        "requirement": "First real training round: PEFT LoRA/QLoRA via TRL SFTTrainer; independent adapter dir + seed + config",
        "status": "plan_ready",
        "evidence_label": "静态代码审计",
        "refs": ["trl.trainer.sft_trainer.SFTTrainer", "peft.get_peft_model"],
    },
    {
        "id": "methods_candidates",
        "requirement": "Candidate methods only (not all required now): LoRA, QLoRA, SFT, DPO, GRPO, RLVR, distillation, process supervision, rejection sampling, continued pretraining",
        "status": "documented",
        "evidence_label": "静态代码审计",
    },
    {
        "id": "teacher_lesson",
        "requirement": "Do not assume teacher answers beat gold; preserve Stage1 finding",
        "status": "inherited",
        "evidence_label": "已实际执行",
        "refs": ["research/genesis-core-selection/reports/stage1_results.md"],
    },
    {
        "id": "no_bench_train_leak",
        "requirement": "Quick60/Full300 items and answers must not enter training sets",
        "status": "policy_ready",
        "evidence_label": "静态代码审计",
    },
]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=Path("evidence/posttrain-compat-checklist.json"))
    args = ap.parse_args()
    payload = {
        "schema": "genesis.gpt_oss_120b.posttrain_compat.v1",
        "created_at": datetime.now(timezone.utc).astimezone().isoformat(),
        "model": PINNED,
        "training_started": False,
        "checklist": CHECKLIST,
        "next_gpu_actions": [
            "Load pinned revision read-only",
            "Enumerate named modules for LoRA targets",
            "Dry-run one forward+backward on tiny batch with LoRA",
            "Save adapter to separate directory; verify base file hashes unchanged",
        ],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "out": str(args.out), "n_checks": len(CHECKLIST)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
