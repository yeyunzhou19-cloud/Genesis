#!/usr/bin/env python3
"""Real-evaluation interface for Quick60 / Full300 against an OpenAI-compatible endpoint (P0-07).

Reuses evaluators/scorer.py (score_quick60 / check_answer) and
evaluators/full300_checker.py (score_full300). Does not invent a second scorer.
Does not modify locked scoring_scheme_v1.json.
Does not use benchmark items as training data.

Simulation must be explicit via --simulate (evidence_label=模拟验证).
Real runs: resume completed ids, pass reasoning_effort, score with existing
evaluators, nonzero exit when endpoint calls fail.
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

from full300_checker import score_full300  # noqa: E402
from scorer import QUICK60, score_quick60  # noqa: E402

PINNED_MODEL = "openai/gpt-oss-120b"
PINNED_REVISION = "b5c939de8f754692c1647ca79fbf85e8c1e70f8a"
REASONING_EFFORTS = ("low", "medium", "high")


def post_chat(
    base_url: str,
    model: str,
    messages: list[dict[str, str]],
    max_tokens: int,
    timeout: float,
    *,
    reasoning_effort: str | None = None,
    temperature: float = 0.0,
) -> dict[str, Any]:
    url = base_url.rstrip("/") + "/v1/chat/completions"
    body_obj: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    # Official Harmony / gpt-oss stack accepts reasoning_effort on chat completions
    # when the server understands it (vLLM gpt-oss). Harmless for fake local servers
    # that ignore unknown fields.
    if reasoning_effort:
        body_obj["reasoning_effort"] = reasoning_effort
    body = json.dumps(body_obj).encode()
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


def _atomic_write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def resume_state(out_dir: Path, kind: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Load prior answers/meta for resume. Missing files → empty."""
    answers_path = out_dir / f"{kind}_answers.json"
    meta_path = out_dir / f"{kind}_meta.json"
    answers: dict[str, Any] = {}
    meta_rows: list[dict[str, Any]] = []
    if answers_path.exists():
        raw = _load_json(answers_path)
        if isinstance(raw, dict):
            answers = raw
    if meta_path.exists():
        raw_m = _load_json(meta_path)
        if isinstance(raw_m, list):
            meta_rows = raw_m
    return answers, meta_rows


def score_answers(kind: str, answers: dict[str, Any]) -> dict[str, Any]:
    """Reuse locked evaluators. Non-string / None answers score as empty string."""
    cleaned = {k: (v if isinstance(v, str) else "") for k, v in answers.items()}
    if kind == "quick60":
        return score_quick60(cleaned)
    if kind == "full300":
        return score_full300(cleaned)
    raise ValueError(kind)


def run_real(
    kind: str,
    base_url: str,
    model: str,
    out_dir: Path,
    limit: int | None,
    max_tokens: int,
    timeout: float,
    *,
    reasoning_effort: str = "medium",
    resume: bool = True,
) -> tuple[dict[str, Any], int]:
    items = load_items(kind)
    if limit is not None:
        items = items[:limit]
    out_dir.mkdir(parents=True, exist_ok=True)

    answers, meta_rows = resume_state(out_dir, kind) if resume else ({}, [])
    meta_by_id = {str(r.get("id")): r for r in meta_rows if isinstance(r, dict)}
    call_failures = 0
    newly_called = 0

    for item in items:
        iid = str(item.get("id"))
        prior = answers.get(iid)
        prior_meta = meta_by_id.get(iid)
        # Resume: keep successful prior answers; retry previous failures.
        if (
            resume
            and isinstance(prior, str)
            and prior.strip()
            and prior_meta
            and prior_meta.get("error") is None
        ):
            continue

        t0 = time.perf_counter()
        err = None
        content = None
        try:
            resp = post_chat(
                base_url,
                model,
                [{"role": "user", "content": prompt_of(item)}],
                max_tokens,
                timeout,
                reasoning_effort=reasoning_effort,
            )
            content = resp["choices"][0]["message"].get("content")
            answers[iid] = content
            newly_called += 1
            if not isinstance(content, str) or not content.strip():
                err = "empty_content"
                call_failures += 1
        except Exception as e:  # noqa: BLE001
            err = str(e)
            answers[iid] = None
            call_failures += 1
            newly_called += 1
        dt = time.perf_counter() - t0
        meta_by_id[iid] = {
            "id": iid,
            "latency_s": dt,
            "error": err,
            "reasoning_effort": reasoning_effort,
            "evidence_label": "已实际执行" if err is None else "已实际执行(调用失败)",
        }
        # Checkpoint after each item (resume-friendly, mirrors gpt_oss_quick60.save)
        _atomic_write(out_dir / f"{kind}_answers.json", answers)
        _atomic_write(out_dir / f"{kind}_meta.json", list(meta_by_id.values()))

    meta_list = list(meta_by_id.values())
    scored = score_answers(kind, answers)
    # Never present machine_accuracy from a failed/empty run as a formal 120B score without context.
    result = {
        "schema": "genesis.gpt_oss_120b.real_eval.v1",
        "kind": kind,
        "simulate": False,
        "model": model,
        "base_url": base_url,
        "pinned_revision_expected": PINNED_REVISION,
        "reasoning_effort": reasoning_effort,
        "n": len(items),
        "n_answered_nonempty": sum(1 for it in items if isinstance(answers.get(str(it.get("id"))), str) and str(answers.get(str(it.get("id")))).strip()),
        "n_call_failures": call_failures,
        "n_newly_called": newly_called,
        "resumed": resume,
        "answers_path": str(out_dir / f"{kind}_answers.json"),
        "meta_path": str(out_dir / f"{kind}_meta.json"),
        "score_path": str(out_dir / f"{kind}_score.json"),
        "score": scored,
        "scoring_note": "Scored with evaluators/scorer.py or full300_checker.py; locked weights unchanged.",
        "evidence_label": "已实际执行",
        "warning": None if call_failures == 0 else "One or more endpoint calls failed; do not treat partial zeros as a clean baseline.",
    }
    _atomic_write(out_dir / f"{kind}_score.json", scored)
    _atomic_write(out_dir / f"{kind}_run.json", result)
    # Nonzero when any real call failed (including empty content).
    exit_code = 0 if call_failures == 0 else 1
    return result, exit_code


def run_simulate(kind: str, out_dir: Path, limit: int | None) -> dict[str, Any]:
    items = load_items(kind)
    if limit is not None:
        items = items[:limit]
    out_dir.mkdir(parents=True, exist_ok=True)
    answers = {str(it.get("id")): f"[SIMULATED placeholder for {it.get('id')}]" for it in items}
    # Score simulated answers so the pipeline is exercised, but label clearly.
    scored = score_answers(kind, answers)
    result = {
        "schema": "genesis.gpt_oss_120b.real_eval.v1",
        "kind": kind,
        "simulate": True,
        "n": len(items),
        "score": scored,
        "evidence_label": "模拟验证",
        "warning": "SIMULATED — not a model score. Do not report as GPT-OSS-120B capability.",
    }
    _atomic_write(out_dir / f"{kind}_answers.simulated.json", answers)
    _atomic_write(out_dir / f"{kind}_score.simulated.json", scored)
    _atomic_write(out_dir / f"{kind}_run.simulated.json", result)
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
    ap.add_argument(
        "--reasoning-effort",
        choices=REASONING_EFFORTS,
        default="medium",
        help="Harmony / gpt-oss reasoning effort (low|medium|high)",
    )
    ap.add_argument("--no-resume", action="store_true", help="Ignore prior answers in out-dir")
    ap.add_argument("--simulate", action="store_true", help="Explicit simulation only; labels output as 模拟验证")
    args = ap.parse_args()

    if args.simulate:
        result = run_simulate(args.suite, args.out_dir, args.limit)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    result, code = run_real(
        args.suite,
        args.base_url,
        args.model,
        args.out_dir,
        args.limit,
        args.max_tokens,
        args.timeout,
        reasoning_effort=args.reasoning_effort,
        resume=not args.no_resume,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
