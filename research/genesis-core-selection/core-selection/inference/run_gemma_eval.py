#!/usr/bin/env python3
"""Gemma 4 31B evaluation entrypoint.

Defaults to google/gemma-4-31B-it @ pinned revision. Reuses inference/run_real_eval.py
scorers and resume logic — does not invent a second scorer or change locked weights.

--simulate remains explicitly labeled 模拟验证.
Real scores stay empty until a local endpoint serves the 31B IT weights.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INF = ROOT / "inference"
if str(INF) not in sys.path:
    sys.path.insert(0, str(INF))

import run_real_eval as real  # noqa: E402

PINNED_IT_MODEL = "google/gemma-4-31B-it"
PINNED_IT_REVISION = "842da3794eaa0b77d5f08bae87a17459d91ff475"
DEFAULT_SERVED = f"{PINNED_IT_MODEL}@{PINNED_IT_REVISION}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--suite", choices=["quick60", "full300"], required=True)
    ap.add_argument("--base-url", default=os.environ.get("OPENAI_BASE_URL", "http://127.0.0.1:8000"))
    ap.add_argument("--model", default=os.environ.get("OPENAI_MODEL", DEFAULT_SERVED))
    ap.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Default: gemma-4-31b/evidence/eval-<suite>",
    )
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--max-tokens", type=int, default=1024)
    ap.add_argument("--timeout", type=float, default=120.0)
    ap.add_argument(
        "--reasoning-effort",
        choices=real.REASONING_EFFORTS,
        default=None,
        help="Optional; Gemma servers may ignore. Passed through when set.",
    )
    ap.add_argument("--no-resume", action="store_true")
    ap.add_argument("--simulate", action="store_true", help="Explicit simulation only; 模拟验证")
    args = ap.parse_args()

    out_dir = args.out_dir or (ROOT / "gemma-4-31b" / "evidence" / f"eval-{args.suite}")

    if args.simulate:
        result = real.run_simulate(args.suite, out_dir, args.limit)
        result["model_route"] = "gemma-4-31b"
        result["pinned_model"] = PINNED_IT_MODEL
        result["pinned_revision"] = PINNED_IT_REVISION
        result["note"] = "模拟验证 — not a formal Gemma 31B baseline"
        print(__import__("json").dumps(result, ensure_ascii=False, indent=2))
        return 0

    # Real path: reuse run_real. Gemma 4 IT does NOT ignore reasoning_effort:
    # on vLLM 0.36, sending reasoning_effort=medium makes the model emit a
    # leading "thought" channel inside message.content and often run to
    # max_tokens before the final answer (observed 2026-12-29 on H800).
    # The Gemma chat template defaults enable_thinking=false, so only forward
    # reasoning_effort when the caller explicitly sets --reasoning-effort.
    effort = args.reasoning_effort
    result, code = real.run_real(
        args.suite,
        args.base_url,
        args.model,
        out_dir,
        args.limit,
        args.max_tokens,
        args.timeout,
        reasoning_effort=effort,
        resume=not args.no_resume,
    )
    result["model_route"] = "gemma-4-31b"
    result["pinned_model"] = PINNED_IT_MODEL
    result["pinned_revision"] = PINNED_IT_REVISION
    print(__import__("json").dumps(result, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
