"""full300 评分入口。

复用 evaluators/scorer.py 中已收紧的检查方式（choice、yesno、json_fields、code_tests、rubric 等），
不修改 scorer.py，也不修改锁定的 scoring_scheme_v1.json。

full300 额外支持：
- exact 题可带 accept 列表：整段回答（去首尾空白）等于 expected 或 accept 中任一项即通过。
  仍然是整段精确匹配，不做关键词包含判断。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evaluators"))
from scorer import _apply_constraints, check_answer  # noqa: E402

FULL300 = ROOT / "benchmarks" / "full300" / "full300.json"


def check_full300(q: dict[str, Any], answer: str) -> dict[str, Any]:
    if q.get("check_type") == "exact" and q.get("accept"):
        a = (answer or "").strip()
        allowed = [str(q.get("expected"))] + [str(x) for x in q["accept"]]
        ok = a in allowed
        ok, notes = _apply_constraints(q, a, ok)
        return {
            "id": q["id"],
            "area": q["area"],
            "machine_checkable": bool(q.get("machine_checkable")),
            "passed": ok,
            "score": 1.0 if ok else 0.0,
            "status": "已评分",
            "detail": f"exact_accept:{allowed}" + (";" + ",".join(notes) if notes else ""),
        }
    return check_answer(q, answer)


def score_full300(answers: dict[str, str], path: Path = FULL300) -> dict[str, Any]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    items = []
    by_area: dict[str, list[float]] = {}
    for q in data["questions"]:
        r = check_full300(q, answers.get(q["id"], ""))
        items.append(r)
        if r.get("machine_checkable") and r.get("score") is not None:
            by_area.setdefault(q["area"], []).append(float(r["score"]))
    machine = [r for r in items if r.get("machine_checkable") and r.get("score") is not None]
    return {
        "benchmark": data.get("version"),
        "evidence_label": "已实际执行" if answers else "尚未验证",
        "n_total": len(items),
        "n_machine_scored": len(machine),
        "machine_accuracy": (sum(r["score"] for r in machine) / len(machine)) if machine else None,
        "area_raw": {k: sum(v) / len(v) for k, v in by_area.items()},
        "items": items,
        "note": "rubric 题需人工评审，不计入机评准确率；本结果不是 100 分制综合分。",
    }


if __name__ == "__main__":
    print(json.dumps(score_full300({}), ensure_ascii=False, indent=2)[:600])
