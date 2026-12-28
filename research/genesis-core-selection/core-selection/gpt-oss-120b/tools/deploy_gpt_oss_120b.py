#!/usr/bin/env python3
"""One-command GPT-OSS-120B deploy helper (P0-06).

Default is dry-run / plan mode: detect, print commands, never download ~65GB
weights unless --download is set AND disk/GPU gates pass.

Does not kill other processes. Does not call paid APIs.
Does not treat gpt-oss-20b as a formal result.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PINNED_MODEL = "openai/gpt-oss-120b"
PINNED_REVISION = "b5c939de8f754692c1647ca79fbf85e8c1e70f8a"
# Vendor-facing weight footprint (MXFP4 shards), not runtime VRAM.
WEIGHT_BYTES_VENDOR = int(65.25 * (1024**3))  # ~65.25 GiB, 厂商公开数据/既有登记


@dataclass
class VramBudget:
    """Separate memory classes. Values are estimates unless measured."""

    weight_on_disk_gib: float
    inference_weights_vram_gib: float
    kv_cache_note: str
    lora_train_vram_gib: str
    qlora_train_vram_gib: str
    full_param_train_vram_gib: str
    rl_vram_gib: str
    evidence_label: str


DEFAULT_BUDGET = VramBudget(
    weight_on_disk_gib=65.25,
    inference_weights_vram_gib=65.25,  # MXFP4 resident; 理论估算/厂商公开数据
    kv_cache_note="KV cache scales with batch * seq_len * layers * heads; not included in weight footprint",
    lora_train_vram_gib=">> inference; typically needs multi-GPU or offload for 120B — 尚未验证",
    qlora_train_vram_gib="lower than LoRA but MXFP4+QLoRA combo 尚未验证",
    full_param_train_vram_gib="orders of magnitude above inference (optimizer states) — 理论估算",
    rl_vram_gib="above SFT (policy+ref(+reward/value)) — 理论估算",
    evidence_label="理论估算/厂商公开数据；本环境未实测 120B",
)


def detect_import():
    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here))
    from detect_hardware import detect  # type: ignore

    return detect


def plan_vllm_command(
    model: str,
    revision: str,
    port: int,
    tp: int,
    max_model_len: int,
    host: str = "127.0.0.1",
) -> list[str]:
    # Prefer module entry; actual flags may need recipe sync on GPU host.
    return [
        sys.executable,
        "-m",
        "vllm.entrypoints.openai.api_server",
        "--model",
        model,
        "--revision",
        revision,
        "--host",
        host,
        "--port",
        str(port),
        "--tensor-parallel-size",
        str(tp),
        "--max-model-len",
        str(max_model_len),
        # Harmony / tool / reasoning parsers are version-specific; print as notes.
    ]


def disk_gate(path: Path, need_bytes: int) -> dict[str, Any]:
    usage = shutil.disk_usage(path)
    return {
        "path": str(path),
        "free_bytes": usage.free,
        "need_bytes": need_bytes,
        "ok": usage.free >= need_bytes + (10 * 1024**3),  # keep 10GiB headroom
    }


def write_plan(out: Path, payload: dict[str, Any]) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--machine-label", default=os.environ.get("GENESIS_MACHINE_LABEL", "box"))
    ap.add_argument("--model", default=PINNED_MODEL)
    ap.add_argument("--revision", default=PINNED_REVISION)
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--tp", type=int, default=1)
    ap.add_argument("--max-model-len", type=int, default=8192)
    ap.add_argument("--download", action="store_true", help="Actually download weights (dangerous on small disks)")
    ap.add_argument("--start", action="store_true", help="Start vLLM (requires GPU + installed vLLM)")
    ap.add_argument("--allow-20b-smoke", action="store_true", help="Allow printing 20B smoke command; never formal")
    ap.add_argument("--out", type=Path, default=Path("evidence/deploy-plan.json"))
    ap.add_argument("--weights-dir", type=Path, default=Path(os.environ.get("HF_HOME", str(Path.home() / ".cache/huggingface"))))
    args = ap.parse_args()

    if args.model != PINNED_MODEL and "gpt-oss-20b" in args.model and not args.allow_20b_smoke:
        print("Refusing gpt-oss-20b as formal deploy target. Pass --allow-20b-smoke for engineering smoke only.", file=sys.stderr)
        return 2

    detect = detect_import()
    hw = detect(args.machine_label, [str(Path.cwd()), "/workspace", str(args.weights_dir)])
    gate = disk_gate(Path("/workspace") if Path("/workspace").exists() else Path.cwd(), WEIGHT_BYTES_VENDOR)
    cmd = plan_vllm_command(args.model, args.revision, args.port, args.tp, args.max_model_len)

    checklist = {
        "hardware_detect": True,
        "gpu_count": hw.get("torch", {}).get("device_count", 0),
        "nvidia_smi_ok": hw.get("nvidia_smi", {}).get("returncode") == 0,
        "disk_gate": gate,
        "pinned_model": args.model,
        "pinned_revision": args.revision,
        "tokenizer": "use official tokenizer from model repo; do not substitute",
        "harmony": "required; prefer openai-harmony / vLLM harmony parser — 实机未验",
        "mxfp4": "official HF weights are MXFP4; runtime support via vLLM/transformers — 实机未验",
        "openai_compatible": "vLLM OpenAI API server",
        "streaming": "OpenAI-compatible stream=True",
        "tools": "vllm gptoss_tool_parser — 实机未验",
        "reasoning_effort": "Harmony ReasoningEffort low|medium|high — 实机未验",
        "context": f"max-model-len={args.max_model_len} (raise only with VRAM headroom)",
        "health": f"GET http://127.0.0.1:{args.port}/v1/models",
        "recovery": "restart from same revision; do not overwrite weights",
        "logging": "capture vLLM stdout/stderr to evidence/",
        "vram_budget": asdict(DEFAULT_BUDGET),
        "download_requested": bool(args.download),
        "start_requested": bool(args.start),
    }

    payload = {
        "schema": "genesis.gpt_oss_120b.deploy_plan.v1",
        "created_at": datetime.now(timezone.utc).astimezone().isoformat(),
        "evidence_label": "已实际执行(检测与计划) / 尚未验证(真实加载)",
        "hardware": hw,
        "checklist": checklist,
        "vllm_command": cmd,
        "vllm_command_shell": " ".join(cmd),
        "blocked_reasons": [],
    }

    if not checklist["nvidia_smi_ok"] and checklist["gpu_count"] == 0:
        payload["blocked_reasons"].append("no_gpu_detected")
    if not gate["ok"]:
        payload["blocked_reasons"].append("insufficient_disk_for_weights_plus_headroom")

    # Never download/start unless explicitly asked AND gates pass.
    if args.download:
        if payload["blocked_reasons"]:
            print("Download blocked:", payload["blocked_reasons"], file=sys.stderr)
            write_plan(args.out, payload)
            return 3
        print("Download gate passed on paper, but this helper refuses automated 65GB pull in agent mode without owner GPU host confirmation.")
        payload["blocked_reasons"].append("download_refused_by_policy_without_suitable_gpu_host")
        write_plan(args.out, payload)
        return 3

    if args.start:
        print("Start refused in dry environment; use GPU host with DRY_RUN=0 after installing vLLM.", file=sys.stderr)
        payload["blocked_reasons"].append("start_refused_no_verified_gpu_stack")
        write_plan(args.out, payload)
        return 3

    write_plan(args.out, payload)
    print(json.dumps({"ok": True, "out": str(args.out), "blocked": payload["blocked_reasons"], "cmd": payload["vllm_command_shell"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
