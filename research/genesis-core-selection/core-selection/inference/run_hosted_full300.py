#!/usr/bin/env python3
"""通过已部署的在线接口跑 full300。

默认只做 dry-run：写出将要发送的请求，不联网，不产生费用。
真实调用必须同时满足：
- 命令行传入 --live
- 环境变量 GENESIS_ALLOW_PAID_API=yes
- 对应提供方的 API key 已放在环境变量中

密钥不会写入输出文件。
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
sys.path.insert(0, str(ROOT / "evaluators"))
from full300_checker import score_full300  # noqa: E402

FULL300 = ROOT / "benchmarks" / "full300" / "full300.json"

# 2026-12-29 公开目录核对。B 在 Featherless 上为 not_deployed，默认不调用。
ROUTES = {
    "A": {
        "model_id": "google/gemma-4-12B-it",
        "provider": "nanogpt",
        "base_url": "https://api.nano-gpt.com/api/v1",
        "hosted_model": "gemma-4-12b-it",
        "key_env": "NANOGPT_API_KEY",
        "callable": True,
        "note": "NanoGPT 页面写明 2027-01-04 下线，上下文 32.8K。",
    },
    "B": {
        "model_id": "nvidia/Nemotron-Labs-Cascade-3-30B-A3B",
        "provider": "featherless",
        "base_url": "https://api.featherless.ai/v1",
        "hosted_model": "nvidia/Nemotron-Labs-Cascade-3-30B-A3B",
        "key_env": "FEATHERLESS_API_KEY",
        "callable": False,
        "note": "Featherless 状态为 not_deployed，未确认可调用。",
    },
    "C": {
        "model_id": "openai/gpt-oss-120b",
        "provider": "featherless",
        "base_url": "https://api.featherless.ai/v1",
        "hosted_model": "openai/gpt-oss-120b",
        "key_env": "FEATHERLESS_API_KEY",
        "callable": True,
        "note": "Featherless 状态 active，页面标 FP8。",
    },
    "D": {
        "model_id": "Qwen/Qwen4-35B-A3B",
        "provider": "featherless",
        "base_url": "https://api.featherless.ai/v1",
        "hosted_model": "Qwen/Qwen4-35B-A3B",
        "key_env": "FEATHERLESS_API_KEY",
        "callable": True,
        "note": "Featherless 状态 active，量化覆盖 BF16。",
    },
    "E": {
        "model_id": "google/gemma-4-E2B-it",
        "provider": "featherless",
        "base_url": "https://api.featherless.ai/v1",
        "hosted_model": "google/gemma-4-E2B-it",
        "key_env": "FEATHERLESS_API_KEY",
        "callable": True,
        "note": "Featherless 状态 active，页面标 BF16。",
    },
}


def load_questions(limit: int | None) -> list[dict[str, Any]]:
    data = json.loads(FULL300.read_text(encoding="utf-8"))
    qs = data["questions"]
    if limit is not None:
        qs = qs[:limit]
    return qs


def build_payload(route: dict[str, Any], prompt: str, max_tokens: int) -> dict[str, Any]:
    return {
        "model": route["hosted_model"],
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.7,
        "max_tokens": max_tokens,
    }


def call_chat(route: dict[str, Any], payload: dict[str, Any], api_key: str, timeout: int) -> dict[str, Any]:
    url = route["base_url"].rstrip("/") + "/chat/completions"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    started = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            status = resp.status
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        return {
            "ok": False,
            "http_status": exc.code,
            "error": detail,
            "latency_s": round(time.time() - started, 3),
            "output_text": "",
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "ok": False,
            "http_status": None,
            "error": type(exc).__name__,
            "latency_s": round(time.time() - started, 3),
            "output_text": "",
        }
    text = ""
    choices = body.get("choices") or []
    if choices:
        msg = choices[0].get("message") or {}
        text = msg.get("content") or ""
        if not text and isinstance(choices[0].get("text"), str):
            text = choices[0]["text"]
    usage = body.get("usage") or {}
    return {
        "ok": True,
        "http_status": status,
        "latency_s": round(time.time() - started, 3),
        "output_text": text,
        "usage": {
            "prompt_tokens": usage.get("prompt_tokens"),
            "completion_tokens": usage.get("completion_tokens"),
            "total_tokens": usage.get("total_tokens"),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidates", default="A,C,D,E")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--max-tokens", type=int, default=2048)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--include-undeployed", action="store_true")
    parser.add_argument("--out", default=str(ROOT / "experiments" / "hosted-full300"))
    args = parser.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    questions = load_questions(args.limit)
    selected = [c.strip().upper() for c in args.candidates.split(",") if c.strip()]

    live = bool(args.live)
    if live and os.environ.get("GENESIS_ALLOW_PAID_API") != "yes":
        raise SystemExit("拒绝真实调用：未设置 GENESIS_ALLOW_PAID_API=yes。")

    summary = []
    for cid in selected:
        route = ROUTES[cid]
        if not route["callable"] and not args.include_undeployed:
            summary.append({"candidate_id": cid, "skipped": True, "reason": route["note"]})
            continue
        records = []
        answers: dict[str, str] = {}
        for q in questions:
            payload = build_payload(route, q["prompt"], args.max_tokens)
            rec: dict[str, Any] = {
                "id": q["id"],
                "candidate_id": cid,
                "provider": route["provider"],
                "hosted_model": route["hosted_model"],
                "request": payload,
            }
            if not live:
                rec["evidence_label"] = "模拟验证"
                rec["note"] = "dry-run，未发送请求"
            else:
                key = os.environ.get(route["key_env"], "")
                if not key:
                    raise SystemExit(f"拒绝真实调用：缺少环境变量 {route['key_env']}。")
                result = call_chat(route, payload, key, args.timeout)
                rec.update(result)
                rec["evidence_label"] = "已实际执行" if result.get("ok") else "尚未验证"
                answers[q["id"]] = result.get("output_text") or ""
            records.append(rec)
        cand_path = out_dir / f"{cid}_{'live' if live else 'dry_run'}.json"
        scored = score_full300(answers) if live else None
        cand_path.write_text(
            json.dumps(
                {
                    "candidate_id": cid,
                    "route": {k: v for k, v in route.items() if k != "key_env"},
                    "mode": "live" if live else "dry_run",
                    "n": len(records),
                    "records": records,
                    "score": scored,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        summary.append(
            {
                "candidate_id": cid,
                "mode": "live" if live else "dry_run",
                "n": len(records),
                "path": str(cand_path),
                "provider": route["provider"],
            }
        )
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
