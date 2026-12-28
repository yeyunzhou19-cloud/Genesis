#!/usr/bin/env python3
"""One-command GPT-OSS-120B deploy helper (P0-06).

Default is dry-run / plan mode: detect hardware, print single/multi-GPU
commands, optionally verify local files. Never downloads ~65GB weights
unless --download is set AND the disk gate passes.

Download uses HTTP Range resumable GETs (huggingface_hub resume when
available). Integrity checks use HF LFS oid (SHA-256) + sizes from the
pinned revision manifest.

Does not kill other processes. Does not call paid APIs.
Does not start vLLM from this helper (--start always refused here).
Does not treat gpt-oss-20b as a formal result.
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

PINNED_MODEL = "openai/gpt-oss-120b"
PINNED_REVISION = "b5c939de8f754692c1647ca79fbf85e8c1e70f8a"
WEIGHT_BYTES_VENDOR = int(65.25 * (1024**3))  # ~65.25 GiB, 厂商公开数据/既有登记
HF_TREE_API = "https://huggingface.co/api/models/{model}/tree/{revision}"
HF_RESOLVE = "https://huggingface.co/{model}/resolve/{revision}/{path}"
MANIFEST_NAME = "hf_weight_manifest_b5c939de.json"
DISK_HEADROOM = 10 * 1024**3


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
    inference_weights_vram_gib=65.25,
    kv_cache_note="KV cache scales with batch * seq_len * layers * heads; not included in weight footprint",
    lora_train_vram_gib=">> inference; typically needs multi-GPU or offload for 120B — 尚未验证",
    qlora_train_vram_gib="lower than LoRA but MXFP4+QLoRA combo 尚未验证",
    full_param_train_vram_gib="orders of magnitude above inference (optimizer states) — 理论估算",
    rl_vram_gib="above SFT (policy+ref(+reward/value)) — 理论估算",
    evidence_label="理论估算/厂商公开数据；本环境未实测 120B",
)


def detect_import() -> Callable[..., dict[str, Any]]:
    here = Path(__file__).resolve().parent
    if str(here) not in sys.path:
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
    """Record single-GPU and multi-GPU launch commands (not executed)."""
    single = plan_vllm_command(model, revision, port, tp=1, max_model_len=max_model_len)
    multi_tp = max(2, gpu_count) if gpu_count and gpu_count > 1 else 2
    multi = plan_vllm_command(model, revision, port, tp=multi_tp, max_model_len=max_model_len)
    return {
        "single_gpu": {"tp": 1, "argv": single, "shell": " ".join(single)},
        "multi_gpu": {
            "tp": multi_tp,
            "argv": multi,
            "shell": " ".join(multi),
            "note": "tp should match visible GPU count on the host; 120B MXFP4 usually needs multi-GPU or large VRAM — 尚未验证",
        },
        "harmony_notes": [
            "Prefer vLLM Harmony / gptoss parsers matching installed vLLM version",
            "ReasoningEffort: low|medium|high",
            "Do not start from this helper; run on a verified GPU host",
        ],
    }


def disk_gate(path: Path, need_bytes: int, headroom: int = DISK_HEADROOM) -> dict[str, Any]:
    usage = shutil.disk_usage(path)
    return {
        "path": str(path),
        "free_bytes": usage.free,
        "need_bytes": need_bytes,
        "headroom_bytes": headroom,
        "ok": usage.free >= need_bytes + headroom,
    }


def download_safety_gate(disk: dict[str, Any], *, force_unsafe: bool = False) -> dict[str, Any]:
    """Refuse download only for disk/explicit safety — never solely because an agent runs."""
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
    """Integrity check against official size / LFS sha256. Testable on tiny fixtures."""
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


def load_bundled_manifest() -> dict[str, Any]:
    path = Path(__file__).resolve().parent / MANIFEST_NAME
    return json.loads(path.read_text(encoding="utf-8"))


def fetch_hf_tree_manifest(model: str, revision: str, timeout: float = 60.0) -> dict[str, Any]:
    """Live HF API tree → size + LFS oid (sha256). Falls back to bundled manifest on failure."""
    url = HF_TREE_API.format(model=model, revision=revision)
    req = urllib.request.Request(url, headers={"User-Agent": "genesis-gpt-oss-deploy/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            tree = json.loads(resp.read().decode())
    except Exception as e:  # noqa: BLE001
        bundled = load_bundled_manifest()
        bundled["live_fetch_error"] = str(e)
        bundled["source_mode"] = "bundled_fallback"
        return bundled
    files = []
    for item in tree if isinstance(tree, list) else []:
        if item.get("type") and item.get("type") != "file":
            continue
        p = item.get("path") or item.get("rfilename")
        if not p:
            continue
        lfs = item.get("lfs") or {}
        oid = lfs.get("oid") or lfs.get("sha256")
        files.append(
            {
                "path": p,
                "size": int(lfs.get("size") or item.get("size") or 0),
                "sha256": oid,
                "git_oid": item.get("oid"),
            }
        )
    return {
        "schema": "genesis.gpt_oss_120b.hf_weight_manifest.v1",
        "model_id": model,
        "revision": revision,
        "source": url,
        "source_mode": "live_api",
        "evidence_label": "厂商公开数据 / Hugging Face API",
        "total_bytes_listed": sum(f["size"] for f in files),
        "files": files,
    }


def resolve_url(model: str, revision: str, rel_path: str) -> str:
    return HF_RESOLVE.format(model=model, revision=revision, path=rel_path)


def download_file_resumable(
    url: str,
    dest: Path,
    *,
    expected_size: int | None = None,
    chunk: int = 1024 * 1024,
    timeout: float = 120.0,
    opener: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    """HTTP Range resumable download. Does not require huggingface_hub.

    If huggingface_hub is importable, callers may prefer it; this path stays
    stdlib-only so CPU tests can use a local fake HTTP server.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    existing = dest.stat().st_size if dest.exists() else 0
    if expected_size is not None and existing == expected_size and expected_size > 0:
        return {"path": str(dest), "bytes": existing, "resumed": False, "complete": True, "method": "already_present"}

    headers = {"User-Agent": "genesis-gpt-oss-deploy/1.0"}
    mode = "wb"
    if existing > 0:
        headers["Range"] = f"bytes={existing}-"
        mode = "ab"

    open_url = opener or urllib.request.urlopen
    req = urllib.request.Request(url, headers=headers)
    try:
        resp_cm = open_url(req, timeout=timeout)
    except Exception as e:  # noqa: BLE001
        return {"path": str(dest), "bytes": existing, "resumed": existing > 0, "complete": False, "error": str(e), "method": "http_range"}

    # Support both context-manager responses and test doubles.
    close = getattr(resp_cm, "close", None)
    try:
        status = getattr(resp_cm, "status", None) or getattr(resp_cm, "code", None) or 200
        if existing > 0 and status == 200:
            # Server ignored Range — restart full download.
            existing = 0
            mode = "wb"
        with dest.open(mode) as out:
            while True:
                block = resp_cm.read(chunk)
                if not block:
                    break
                out.write(block)
        final = dest.stat().st_size
        complete = expected_size is None or final == expected_size
        return {
            "path": str(dest),
            "bytes": final,
            "resumed": existing > 0 and status == 206,
            "complete": complete,
            "http_status": status,
            "method": "http_range",
        }
    finally:
        if callable(close):
            close()


def try_huggingface_hub_snapshot(
    model: str,
    revision: str,
    local_dir: Path,
) -> dict[str, Any] | None:
    """Optional resume via huggingface_hub when installed. Returns None if unavailable."""
    try:
        from huggingface_hub import snapshot_download  # type: ignore
    except Exception:
        return None
    path = snapshot_download(
        repo_id=model,
        revision=revision,
        local_dir=str(local_dir),
        resume_download=True,
        local_dir_use_symlinks=False,
    )
    return {"method": "huggingface_hub.snapshot_download", "path": path, "complete": True}


def health_check(base_url: str, timeout: float = 5.0) -> dict[str, Any]:
    """GET /v1/models against an OpenAI-compatible server. Testable with a local fake HTTP server."""
    url = base_url.rstrip("/") + "/v1/models"
    req = urllib.request.Request(url, headers={"User-Agent": "genesis-gpt-oss-deploy/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode()
            data = json.loads(body)
            models = [m.get("id") for m in data.get("data", []) if isinstance(m, dict)]
            return {
                "ok": resp.status == 200,
                "status": resp.status,
                "url": url,
                "model_ids": models,
                "evidence_label": "已实际执行",
            }
    except Exception as e:  # noqa: BLE001
        return {
            "ok": False,
            "status": None,
            "url": url,
            "error": str(e),
            "evidence_label": "已实际执行(调用失败)",
        }


def write_plan(out: Path, payload: dict[str, Any]) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def verify_weights_dir(weights_dir: Path, manifest: dict[str, Any], *, require_sha: bool = True) -> dict[str, Any]:
    rows = []
    for f in manifest.get("files", []):
        rel = f["path"]
        # Prefer HF hub layout snapshots/<rev>/... else flat local_dir
        candidates = [
            weights_dir / rel,
            weights_dir / "snapshots" / manifest.get("revision", PINNED_REVISION) / rel,
            weights_dir / PINNED_MODEL / "snapshots" / manifest.get("revision", PINNED_REVISION) / rel,
        ]
        path = next((c for c in candidates if c.is_file()), candidates[0])
        sha = f.get("sha256") if require_sha else f.get("sha256")
        # Small non-LFS files may lack sha256 in API; size-only then.
        rows.append(
            verify_local_file(
                path,
                expected_size=int(f["size"]) if f.get("size") is not None else None,
                expected_sha256=sha if sha else None,
            )
        )
    ok = all(r["ok"] for r in rows if r["expected_sha256"] or r["expected_size"] is not None)
    return {"ok": ok, "n": len(rows), "files": rows}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--machine-label", default=os.environ.get("GENESIS_MACHINE_LABEL", "box"))
    ap.add_argument("--model", default=PINNED_MODEL)
    ap.add_argument("--revision", default=PINNED_REVISION)
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--tp", type=int, default=1)
    ap.add_argument("--max-model-len", type=int, default=8192)
    ap.add_argument("--download", action="store_true", help="Download weights if disk gate passes (default: no)")
    ap.add_argument("--verify-only", action="store_true", help="Verify local files against HF manifest; no download")
    ap.add_argument("--health-url", default=None, help="If set, GET /v1/models health check")
    ap.add_argument("--start", action="store_true", help="Refused here; print only. Start on GPU host separately.")
    ap.add_argument("--allow-20b-smoke", action="store_true", help="Allow printing 20B smoke command; never formal")
    ap.add_argument("--out", type=Path, default=Path("evidence/deploy-plan.json"))
    ap.add_argument(
        "--weights-dir",
        type=Path,
        default=Path(os.environ.get("GENESIS_GPT_OSS_WEIGHTS", str(Path.home() / ".cache/huggingface/genesis-gpt-oss-120b"))),
    )
    ap.add_argument("--live-manifest", action="store_true", help="Refresh manifest from HF API (else bundled)")
    args = ap.parse_args()

    if args.model != PINNED_MODEL and "gpt-oss-20b" in args.model and not args.allow_20b_smoke:
        print("Refusing gpt-oss-20b as formal deploy target. Pass --allow-20b-smoke for engineering smoke only.", file=sys.stderr)
        return 2

    detect = detect_import()
    disk_root = Path("/workspace") if Path("/workspace").exists() else Path.cwd()
    hw = detect(args.machine_label, [str(Path.cwd()), str(disk_root), str(args.weights_dir)])
    gate = disk_gate(disk_root, WEIGHT_BYTES_VENDOR)
    gpu_count = int(hw.get("torch", {}).get("device_count") or 0)
    launches = plan_launch_commands(args.model, args.revision, args.port, args.max_model_len, gpu_count)
    # Prefer explicit --tp for the "primary" command record
    primary = plan_vllm_command(args.model, args.revision, args.port, args.tp, args.max_model_len)

    if args.live_manifest:
        manifest = fetch_hf_tree_manifest(args.model, args.revision)
    else:
        try:
            manifest = load_bundled_manifest()
            manifest["source_mode"] = "bundled"
        except Exception:
            manifest = fetch_hf_tree_manifest(args.model, args.revision)

    safety = download_safety_gate(gate)
    checklist = {
        "hardware_detect": True,
        "gpu_count": gpu_count,
        "nvidia_smi_ok": hw.get("nvidia_smi", {}).get("returncode") == 0,
        "disk_gate": gate,
        "download_safety": safety,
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
        "recovery": "restart from same revision; do not overwrite weights; HTTP Range resume supported",
        "logging": "capture vLLM stdout/stderr to evidence/",
        "vram_budget": asdict(DEFAULT_BUDGET),
        "download_requested": bool(args.download),
        "start_requested": bool(args.start),
    }

    payload: dict[str, Any] = {
        "schema": "genesis.gpt_oss_120b.deploy_plan.v1",
        "created_at": datetime.now(timezone.utc).astimezone().isoformat(),
        "evidence_label": "已实际执行(检测与计划) / 尚未验证(真实加载)",
        "hardware": hw,
        "checklist": checklist,
        "vllm_command": primary,
        "vllm_command_shell": " ".join(primary),
        "launch_commands": launches,
        "manifest_summary": {
            "revision": manifest.get("revision"),
            "n_files": len(manifest.get("files", [])),
            "total_bytes_listed": manifest.get("total_bytes_listed"),
            "source_mode": manifest.get("source_mode"),
        },
        "blocked_reasons": [],
        "download_result": None,
        "verify_result": None,
        "health_result": None,
    }

    if not checklist["nvidia_smi_ok"] and checklist["gpu_count"] == 0:
        payload["blocked_reasons"].append("no_gpu_detected")
    if not gate["ok"]:
        payload["blocked_reasons"].append("insufficient_disk_for_weights_plus_headroom")

    if args.verify_only:
        payload["verify_result"] = verify_weights_dir(args.weights_dir, manifest)
        write_plan(args.out, payload)
        print(json.dumps({"ok": payload["verify_result"]["ok"], "out": str(args.out), "verify": payload["verify_result"]["ok"]}, ensure_ascii=False, indent=2))
        return 0 if payload["verify_result"]["ok"] else 4

    if args.health_url:
        payload["health_result"] = health_check(args.health_url)
        write_plan(args.out, payload)
        print(json.dumps({"ok": payload["health_result"]["ok"], "health": payload["health_result"]}, ensure_ascii=False, indent=2))
        return 0 if payload["health_result"]["ok"] else 5

    if args.download:
        if not safety["allowed"]:
            print("Download blocked:", safety["reasons"], file=sys.stderr)
            payload["blocked_reasons"].extend(r for r in safety["reasons"] if r not in payload["blocked_reasons"])
            write_plan(args.out, payload)
            return 3
        # Prefer hub snapshot when available; else sequential Range downloads of manifest files.
        hub = try_huggingface_hub_snapshot(args.model, args.revision, args.weights_dir)
        if hub is not None:
            payload["download_result"] = hub
        else:
            results = []
            for f in manifest.get("files", []):
                url = resolve_url(args.model, args.revision, f["path"])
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
