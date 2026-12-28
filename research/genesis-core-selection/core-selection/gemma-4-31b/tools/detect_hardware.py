#!/usr/bin/env python3
"""Hardware/environment detection for Genesis GPT-OSS-120B (P0-05).

Read-only. Does not download weights, kill processes, or start training.
Labels which machine produced each measurement.
Evidence labels: 已实际执行 / 尚未验证 / 理论估算.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _run(cmd: list[str], timeout: float = 15.0) -> dict[str, Any]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return {
            "cmd": cmd,
            "returncode": p.returncode,
            "stdout": (p.stdout or "").strip(),
            "stderr": (p.stderr or "").strip(),
        }
    except FileNotFoundError:
        return {"cmd": cmd, "returncode": 127, "stdout": "", "stderr": "not_found"}
    except Exception as e:  # noqa: BLE001
        return {"cmd": cmd, "returncode": -1, "stdout": "", "stderr": str(e)}


def _mem_bytes() -> dict[str, Any]:
    out: dict[str, Any] = {}
    try:
        if hasattr(os, "sysconf"):
            page = os.sysconf("SC_PAGE_SIZE")
            phys = os.sysconf("SC_PHYS_PAGES")
            if isinstance(page, int) and isinstance(phys, int) and page > 0 and phys > 0:
                out["ram_total_bytes"] = page * phys
    except (ValueError, OSError):
        pass
    if Path("/proc/meminfo").exists():
        info = {}
        for line in Path("/proc/meminfo").read_text(encoding="utf-8", errors="replace").splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                info[k.strip()] = v.strip()
        out["meminfo_MemTotal"] = info.get("MemTotal")
        out["meminfo_MemAvailable"] = info.get("MemAvailable")
    return out


def _disks(paths: list[str]) -> list[dict[str, Any]]:
    rows = []
    for p in paths:
        try:
            u = shutil.disk_usage(p)
            rows.append(
                {
                    "path": p,
                    "total_bytes": u.total,
                    "used_bytes": u.used,
                    "free_bytes": u.free,
                    "free_gib": round(u.free / (1024**3), 2),
                }
            )
        except OSError as e:
            rows.append({"path": p, "error": str(e)})
    return rows


def detect(machine_label: str, extra_disk_paths: list[str] | None = None) -> dict[str, Any]:
    disk_paths = ["/", str(Path.cwd())]
    if extra_disk_paths:
        disk_paths.extend(extra_disk_paths)
    # de-dupe
    seen = set()
    disk_paths = [p for p in disk_paths if not (p in seen or seen.add(p))]

    nvidia = _run(
        [
            "nvidia-smi",
            "--query-gpu=index,name,memory.total,memory.used,memory.free,driver_version,utilization.gpu",
            "--format=csv",
        ]
    )
    nvcc = _run(["nvcc", "--version"])
    torch_info: dict[str, Any] = {"installed": False}
    try:
        import torch  # type: ignore

        torch_info = {
            "installed": True,
            "version": getattr(torch, "__version__", None),
            "cuda_available": bool(torch.cuda.is_available()),
            "cuda_version": getattr(getattr(torch, "version", None), "cuda", None),
            "device_count": int(torch.cuda.device_count()) if torch.cuda.is_available() else 0,
        }
    except Exception as e:  # noqa: BLE001
        torch_info = {"installed": False, "error": str(e)}

    report = {
        "schema": "genesis.gpt_oss_120b.hardware_detect.v1",
        "evidence_label": "已实际执行",
        "machine_label": machine_label,
        "collected_at": datetime.now(timezone.utc).astimezone().isoformat(),
        "platform": {
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "python": sys.version.split()[0],
            "hostname": platform.node(),
        },
        "memory": _mem_bytes(),
        "disks": _disks(disk_paths),
        "nvidia_smi": nvidia,
        "nvcc": nvcc,
        "torch": torch_info,
        "notes": [
            "This report does not estimate training VRAM; see HARDWARE_REQUIREMENTS.md.",
            "Ability to detect hardware != ability to load GPT-OSS-120B.",
        ],
    }
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--machine-label", default=os.environ.get("GENESIS_MACHINE_LABEL", "unlabeled"))
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--disk-path", action="append", default=[])
    args = ap.parse_args()
    report = detect(args.machine_label, args.disk_path)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
