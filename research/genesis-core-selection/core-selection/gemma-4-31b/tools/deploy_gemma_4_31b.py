#!/usr/bin/env python3
"""One-command Gemma 4 31B deploy helper.

Default target is google/gemma-4-31B-it (stage-1 deploy + original eval).
Base google/gemma-4-31B is available via --variant base for later post-training.

Default is dry-run / plan mode: detect hardware, print single/multi-GPU
commands, optionally verify local files. Never downloads ~62GB weights
unless --download is set AND the disk gate passes.

Download uses HTTP Range resumable GETs (huggingface_hub resume when
available). Integrity checks use HF LFS oid (SHA-256) + sizes from the
pinned revision manifest.

Does not kill other processes. Does not call paid APIs.
Does not start vLLM from this helper (--start always refused here).
Does not treat smaller Gemma variants as formal 31B results.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

PINNED_IT_MODEL = "google/gemma-4-31B-it"
PINNED_IT_REVISION = "842da3794eaa0b77d5f08bae87a17459d91ff475"
PINNED_BASE_MODEL = "google/gemma-4-31B"
PINNED_BASE_REVISION = "5bbc2fb1c1b2c611d06e3d9f23c170ba21659d89"
WEIGHT_BYTES_VENDOR = 62546338248  # safetensors only; 厂商公开数据 (HF tree)
WEIGHT_GIB = WEIGHT_BYTES_VENDOR / (1024**3)
HF_RESOLVE = "https://huggingface.co/{model}/resolve/{revision}/{path}"
MANIFEST_IT = "hf_weight_manifest_it_842da379.json"
MANIFEST_BASE = "hf_weight_manifest_base_5bbc2fb1.json"
DISK_HEADROOM = 10 * 1024**3


@dataclass
class VramBudget:
    """Separate memory classes. Values are estimates unless measured."""

    weight_on_disk_gib: float
    inference_bf16_vram_gib: float
    inference_int8_vram_gib: str
    inference_int4_vram_gib: str
    kv_cache_note: str
    lora_train_vram_gib: str
    qlora_train_vram_gib: str
    full_param_train_vram_gib: str
    rl_vram_gib: str
    evidence_label: str


DEFAULT_BUDGET = VramBudget(
    weight_on_disk_gib=round(WEIGHT_GIB, 2),
    inference_bf16_vram_gib=round(WEIGHT_GIB, 2),
    inference_int8_vram_gib="~31–35 GiB weights-class — 理论估算；尚未验证",
    inference_int4_vram_gib="~16–20 GiB weights-class — 理论估算；尚未验证",
    kv_cache_note="KV cache scales with batch * seq_len * layers * heads; not included in weight footprint",
    lora_train_vram_gib="above inference; multi-GPU or offload likely for 31B dense — 理论估算",
    qlora_train_vram_gib="lower than LoRA; 24–48 GiB class may work — 理论估算/尚未验证",
    full_param_train_vram_gib="orders of magnitude above inference (optimizer states) — 理论估算",
    rl_vram_gib="above SFT (policy+ref(+reward/value)) — 理论估算",
    evidence_label="理论估算/厂商公开数据；本环境未实测 Gemma 4 31B",
)


def detect_import() -> Callable[..., dict[str, Any]]:
    here = Path(__file__).resolve().parent
    if str(here) not in sys.path:
        sys.path.insert(0, str(here))
    from detect_hardware import detect  # type: ignore

    return detect


def resolve_variant(variant: str) -> tuple[str, str, str]:
    v = variant.lower().strip()
    if v in {"it", "instruct", "31b-it"}:
        return PINNED_IT_MODEL, PINNED_IT_REVISION, MANIFEST_IT
    if v in {"base", "pt", "pretrained", "31b"}:
        return PINNED_BASE_MODEL, PINNED_BASE_REVISION, MANIFEST_BASE
    raise SystemExit(f"unknown variant: {variant!r} (use it|base)")


def plan_vllm_command(
    model: str,
    revision: str,
    port: int,
    tp: int,
    max_model_len: int,
    host: str = "127.0.0.1",
    served_model_name: str | None = None,
) -> list[str]:
    alias = served_model_name or f"{model}@{revision}"
    return [
        sys.executable,
        "-m",
        "vllm.entrypoints.openai.api_server",
        "--model",
        model,
        "--revision",
        revision,
        "--tokenizer-revision",
        revision,
        "--served-model-name",
        alias,
        "--host",
        host,
        "--port",
        str(port),
        "--tensor-parallel-size",
        str(tp),
        "--max-model-len",
        str(max_model_len),
        "--max-num-seqs",
        "1",
    ]


def plan_launch_commands(
    model: str,
    revision: str,
    port: int,
    max_model_len: int,
    gpu_count: int,
) -> dict[str, Any]:
    single = plan_vllm_command(model, revision, port, tp=1, max_model_len=max_model_len)
    multi_tp = max(2, gpu_count) if gpu_count and gpu_count > 1 else 2
    multi = plan_vllm_command(model, revision, port, tp=multi_tp, max_model_len=max_model_len)
    return {
        "single_gpu": {"tp": 1, "argv": single, "shell": " ".join(single)},
        "multi_gpu": {"tp": multi_tp, "argv": multi, "shell": " ".join(multi)},
        "note": "Commands recorded only; --start is refused in this helper",
    }


def disk_ok_for_weights(free_bytes: int | None) -> dict[str, Any]:
    need = WEIGHT_BYTES_VENDOR + DISK_HEADROOM
    free = int(free_bytes or 0)
    return {
        "ok": free >= need,
        "free_bytes": free,
        "need_bytes": need,
        "weight_bytes": WEIGHT_BYTES_VENDOR,
        "headroom_bytes": DISK_HEADROOM,
    }


def download_safety_gate(disk: dict[str, Any], *, force_unsafe: bool = False) -> dict[str, Any]:
    reasons: list[str] = []
    if not disk.get("ok"):
        reasons.append("insufficient_disk_for_weights_plus_headroom")
    if force_unsafe:
        reasons.append("explicit_safety_block")
    return {
        "allowed": len(reasons) == 0,
        "reasons": reasons,
        "note": "Agent/process presence is not a download refusal reason",
    }


def sha256_file(path: Path, chunk: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            block = f.read(chunk)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def verify_local_file(
    path: Path,
    *,
    expected_size: int | None = None,
    expected_sha256: str | None = None,
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "path": str(path),
        "exists": path.is_file(),
        "ok": False,
        "size": None,
        "sha256": None,
        "expected_size": expected_size,
        "expected_sha256": expected_sha256,
        "errors": [],
    }
    if not path.is_file():
        out["errors"].append("missing")
        return out
    size = path.stat().st_size
    out["size"] = size
    if expected_size is not None and size != expected_size:
        out["errors"].append(f"size_mismatch:got={size}:expected={expected_size}")
    if expected_sha256:
        digest = sha256_file(path)
        out["sha256"] = digest
        if digest.lower() != expected_sha256.lower():
            out["errors"].append("sha256_mismatch")
    out["ok"] = len(out["errors"]) == 0
    return out


def load_bundled_manifest(name: str) -> dict[str, Any]:
    path = Path(__file__).resolve().parent / name
    return json.loads(path.read_text(encoding="utf-8"))


def verify_weights_dir(weights_dir: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    results = []
    for f in manifest.get("files", []):
        p = weights_dir / f["path"]
        results.append(
            verify_local_file(
                p,
                expected_size=int(f["size"]) if f.get("size") is not None else None,
                expected_sha256=f.get("lfs_sha256") or None,
            )
        )
    ok = all(r.get("ok") for r in results) if results else False
    return {"ok": ok, "files": results, "manifest_revision": manifest.get("revision")}


def resolve_url(model: str, revision: str, path: str) -> str:
    return HF_RESOLVE.format(model=model, revision=revision, path=path)


def download_file_resumable(
    url: str,
    dest: Path,
    *,
    expected_size: int | None = None,
    chunk: int = 1024 * 1024,
    timeout: float = 120.0,
    opener: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    dest.parent.mkdir(parents=True, exist_ok=True)
    existing = dest.stat().st_size if dest.exists() else 0
    if expected_size is not None and existing == expected_size and expected_size > 0:
        return {
            "path": str(dest),
            "bytes": existing,
            "resumed": False,
            "complete": True,
            "method": "already_present",
        }

    headers = {"User-Agent": "genesis-gemma-4-31b-deploy/1.0"}
    mode = "wb"
    if existing > 0:
        headers["Range"] = f"bytes={existing}-"
        mode = "ab"

    open_url = opener or urllib.request.urlopen
    req = urllib.request.Request(url, headers=headers)
    try:
        resp_cm = open_url(req, timeout=timeout)
    except Exception as e:  # noqa: BLE001
        return {
            "path": str(dest),
            "bytes": existing,
            "resumed": existing > 0,
            "complete": False,
            "error": str(e),
            "method": "http_range",
        }

    written = existing
    resumed = existing > 0
    try:
        with resp_cm as resp, dest.open(mode) as out:
            while True:
                block = resp.read(chunk)
                if not block:
                    break
                out.write(block)
                written += len(block)
    except Exception as e:  # noqa: BLE001
        return {
            "path": str(dest),
            "bytes": written,
            "resumed": resumed,
            "complete": False,
            "error": str(e),
            "method": "http_range",
        }

    complete = expected_size is None or written == expected_size
    return {
        "path": str(dest),
        "bytes": written,
        "resumed": resumed,
        "complete": complete,
        "method": "http_range",
    }


def try_hub_snapshot(model: str, revision: str, dest: Path) -> dict[str, Any] | None:
    try:
        from huggingface_hub import snapshot_download  # type: ignore
    except Exception:
        return None
    path = snapshot_download(
        repo_id=model,
        revision=revision,
        local_dir=str(dest),
        local_dir_use_symlinks=False,
        resume_download=True,
    )
    return {"method": "huggingface_hub.snapshot_download", "path": path, "complete": True}


def health_check(url: str, timeout: float = 10.0) -> dict[str, Any]:
    target = url.rstrip("/")
    if not target.endswith("/v1/models"):
        target = target + "/v1/models"
    try:
        req = urllib.request.Request(target, headers={"User-Agent": "genesis-gemma-health/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read(65536).decode("utf-8", errors="replace")
            return {"ok": 200 <= resp.status < 300, "status": resp.status, "url": target, "body_head": body[:500]}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "url": target, "error": str(e)}


def write_plan(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--machine-label", default=os.environ.get("GENESIS_MACHINE_LABEL", "box"))
    ap.add_argument("--variant", default="it", help="it (default, stage-1) or base (post-training)")
    ap.add_argument("--model", default=None, help="Override model id (default from --variant)")
    ap.add_argument("--revision", default=None, help="Override revision (default from --variant)")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--tp", type=int, default=1)
    ap.add_argument("--max-model-len", type=int, default=8192)
    ap.add_argument("--download", action="store_true", help="Download weights if disk gate passes (default: no)")
    ap.add_argument("--verify-only", action="store_true", help="Verify local files against HF manifest; no download")
    ap.add_argument("--health-url", default=None, help="If set, GET /v1/models health check")
    ap.add_argument("--start", action="store_true", help="Refused here; print only. Start on GPU host separately.")
    ap.add_argument("--out", type=Path, default=Path("evidence/deploy-plan-gemma.json"))
    ap.add_argument(
        "--weights-dir",
        type=Path,
        default=Path(os.environ.get("GENESIS_GEMMA_WEIGHTS", "weights/gemma-4-31B-it")),
    )
    args = ap.parse_args()

    model, revision, manifest_name = resolve_variant(args.variant)
    if args.model:
        model = args.model
    if args.revision:
        revision = args.revision

    detect = detect_import()
    hw = detect(machine_label=args.machine_label)
    free = None
    try:
        usage = shutil.disk_usage(str(Path.cwd()))
        free = usage.free
    except Exception:
        free = hw.get("disk_free_bytes")
    disk = disk_ok_for_weights(free)
    gate = download_safety_gate(disk)
    manifest = load_bundled_manifest(manifest_name)
    launches = plan_launch_commands(model, revision, args.port, args.max_model_len, int(hw.get("gpu_count") or 0))
    cmd = plan_vllm_command(model, revision, args.port, args.tp, args.max_model_len)

    payload: dict[str, Any] = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "evidence_label": "静态代码审计/厂商公开数据；部署计划非实测",
        "variant": args.variant,
        "model": model,
        "revision": revision,
        "hardware": hw,
        "disk_gate": disk,
        "download_gate": gate,
        "vram_budget": asdict(DEFAULT_BUDGET),
        "manifest": {"name": manifest_name, "revision": manifest.get("revision"), "safetensors_bytes": manifest.get("safetensors_bytes")},
        "weights_dir": str(args.weights_dir),
        "download_requested": bool(args.download),
        "vllm_command": cmd,
        "vllm_command_shell": " ".join(cmd),
        "launch_commands": launches,
        "blocked_reasons": [],
        "formal_note": "Smaller Gemma variants may be used for engineering smoke only; never as formal 31B scores.",
    }

    if not gate["allowed"]:
        payload["blocked_reasons"].extend(gate["reasons"])

    if args.health_url:
        payload["health"] = health_check(args.health_url)

    if args.verify_only:
        payload["verify_result"] = verify_weights_dir(args.weights_dir, manifest)
        write_plan(args.out, payload)
        ok = bool(payload["verify_result"].get("ok"))
        print(json.dumps({"ok": ok, "out": str(args.out), "verify": payload["verify_result"]}, ensure_ascii=False, indent=2))
        return 0 if ok else 2

    if args.download:
        if not gate["allowed"]:
            payload["blocked_reasons"].append("download_refused_by_disk_gate")
            write_plan(args.out, payload)
            print(json.dumps({"ok": False, "blocked": payload["blocked_reasons"], "out": str(args.out)}, ensure_ascii=False, indent=2))
            return 3
        hub = try_hub_snapshot(model, revision, args.weights_dir)
        if hub:
            payload["download_result"] = hub
        else:
            results = []
            for f in manifest.get("files", []):
                url = resolve_url(model, revision, f["path"])
                dest = args.weights_dir / f["path"]
                results.append(
                    download_file_resumable(
                        url,
                        dest,
                        expected_size=int(f["size"]) if f.get("size") else None,
                    )
                )
            payload["download_result"] = {
                "method": "http_range_per_file",
                "files": results,
                "complete": all(r.get("complete") for r in results),
            }
        payload["verify_result"] = verify_weights_dir(args.weights_dir, manifest)
        write_plan(args.out, payload)
        ok = bool(payload["download_result"].get("complete")) and bool(payload["verify_result"].get("ok"))
        print(json.dumps({"ok": ok, "out": str(args.out), "download": payload["download_result"], "verify_ok": payload["verify_result"]["ok"]}, ensure_ascii=False, indent=2))
        return 0 if ok else 3

    if args.start:
        print("Start refused in this helper; use GPU host after installing vLLM. Commands are recorded in launch_commands.", file=sys.stderr)
        payload["blocked_reasons"].append("start_refused_use_gpu_host_with_recorded_commands")
        write_plan(args.out, payload)
        return 3

    write_plan(args.out, payload)
    print(
        json.dumps(
            {
                "ok": True,
                "out": str(args.out),
                "variant": args.variant,
                "model": model,
                "revision": revision,
                "blocked": payload["blocked_reasons"],
                "cmd": payload["vllm_command_shell"],
                "single_gpu": launches["single_gpu"]["shell"],
                "multi_gpu": launches["multi_gpu"]["shell"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
