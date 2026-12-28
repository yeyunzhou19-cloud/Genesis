#!/usr/bin/env python3
"""Real-evaluation interface for Quick60 / Full300 against an OpenAI-compatible endpoint (P0-07).

Simulation must be explicit via --simulate. Never invent scores.
Does not modify locked scoring_scheme_v1.json.
Does not use benchmark items as training data.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "inference") not in sys.path:
    sys.path.insert(0, str(ROOT / "inference"))
if str(ROOT / "evaluators") not in sys.path:
    sys.path.insert(0, str(ROOT / "evaluators"))

PINNED_MODEL = "openai/gpt-oss-120b"
PINNED_REVISION = "b5c939de8f754692c1647ca79fbf85e8c1e70f8a"


def post_chat(base_url: str, model: str, messages: list[dict[str, str]], max_tokens: int, timeout: float) -> dict[str, Any]:
    url = base_url.rstrip("/") + "/v1/chat/completions"
    body = json.dumps(
        {
            "model": model,
            "messages": messages,
            "temperature": 0.0,
            "max_tokens": max_tokens,
        }
    ).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def load_items(kind: str) -> list[dict[str, Any]]:
    if kind == "quick60":
        path = ROOT / "benchmarks/quick60/quick60.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            if "questions" in data:
                return data["questions"]
            if "items" in data:
                return data["items"]
        if isinstance(data, list):
            return data
        raise ValueError(f"unexpected quick60 shape: {type(data)}")
    if kind == "full300":
        path = ROOT / "benchmarks/full300/full300.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            if "questions" in data:
                return data["questions"]
            if "items" in data:
                return data["items"]
        if isinstance(data, list):
            return data
        raise ValueError(f"unexpected full300 shape: {type(data)}")
    raise ValueError(kind)


def prompt_of(item: dict[str, Any]) -> str:
    for k in ("prompt", "question", "input", "text"):
        if k in item and isinstance(item[k], str):
            return item[k]
    raise KeyError(f"no prompt field in item {item.get('id')}")


def run_real(kind: str, base_url: str, model: str, out_dir: Path, limit: int | None, max_tokens: int, timeout: float) -> dict[str, Any]:
    items = load_items(kind)
    if limit is not None:
        items = items[:limit]
    out_dir.mkdir(parents=True, exist_ok=True)
    answers: dict[str, Any] = {}
    meta_rows = []
    for item in items:
        iid = str(item.get("id"))
        t0 = time.perf_counter()
        err = None
        content = None
        try:
            resp = post_chat(base_url, model, [{"role": "user", "content": prompt_of(item)}], max_tokens, timeout)
            content = resp["choices"][0]["message"].get("content")
            answers[iid] = content
        except Exception as e:  # noqa: BLE001
            err = str(e)
            answers[iid] = None
        dt = time.perf_counter() - t0
        meta_rows.append({"id": iid, "latency_s": dt, "error": err, "evidence_label": "已实际执行" if err is None else "已实际执行(调用失败)"})
    result = {
        "schema": "genesis.gpt_oss_120b.real_eval.v1",
        "kind": kind,
        "simulate": False,
        "model": model,
        "base_url": base_url,
        "pinned_revision_expected": PINNED_REVISION,
        "n": len(items),
        "answers_path": str(out_dir / f"{kind}_answers.json"),
        "meta_path": str(out_dir / f"{kind}_meta.json"),
        "scoring_note": "Use evaluators/scorer.py or full300_checker.py separately; do not change locked weights.",
        "evidence_label": "已实际执行",
    }
    (out_dir / f"{kind}_answers.json").write_text(json.dumps(answers, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out_dir / f"{kind}_meta.json").write_text(json.dumps(meta_rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out_dir / f"{kind}_run.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def run_simulate(kind: str, out_dir: Path, limit: int | None) -> dict[str, Any]:
    items = load_items(kind)
    if limit is not None:
        items = items[:limit]
    out_dir.mkdir(parents=True, exist_ok=True)
    answers = {str(it.get("id")): f"[SIMULATED placeholder for {it.get('id')}]" for it in items}
    result = {
        "schema": "genesis.gpt_oss_120b.real_eval.v1",
        "kind": kind,
        "simulate": True,
        "n": len(items),
        "evidence_label": "模拟验证",
        "warning": "SIMULATED — not a model score. Do not report as GPT-OSS-120B capability.",
    }
    (out_dir / f"{kind}_answers.simulated.json").write_text(json.dumps(answers, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out_dir / f"{kind}_run.simulated.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--suite", choices=["quick60", "full300"], required=True)
    ap.add_argument("--base-url", default=os.environ.get("OPENAI_BASE_URL", "http://127.0.0.1:8000"))
    ap.add_argument("--model", default=os.environ.get("OPENAI_MODEL", PINNED_MODEL))
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--max-tokens", type=int, default=1024)
    ap.add_argument("--timeout", type=float, default=120.0)
    ap.add_argument("--simulate", action="store_true", help="Explicit simulation only; labels output as 模拟验证")
    args = ap.parse_args()

    if args.simulate:
        result = run_simulate(args.suite, args.out_dir, args.limit)
    else:
        # Refuse silent empty endpoint failures being scored as zeros without meta.
        result = run_real(args.suite, args.base_url, args.model, args.out_dir, args.limit, args.max_tokens, args.timeout)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
