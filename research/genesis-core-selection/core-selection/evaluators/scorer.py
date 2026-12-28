"""独立评分器：quick60 机评 + 综合分组装。

规则来源：evaluators/scoring_scheme_v1.json（已锁定）。
模型自报完成不作为成功依据。
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCHEME = json.loads((ROOT / "evaluators" / "scoring_scheme_v1.json").read_text(encoding="utf-8"))
QUICK60 = json.loads((ROOT / "benchmarks" / "quick60" / "quick60.json").read_text(encoding="utf-8"))


def _norm(s: str) -> str:
    return (s or "").strip()


def check_answer(q: dict[str, Any], answer: str) -> dict[str, Any]:
    a = _norm(answer)
    ct = q["check_type"]
    exp = q.get("expected")
    ok = False
    detail = ""
    if ct == "exact":
        ok = a == str(exp)
        detail = f"exact:{exp!r}"
    elif ct == "starts_with_any":
        ok = any(a.startswith(x) or a == x for x in exp)
        detail = f"starts_with_any:{exp}"
    elif ct == "contains_any":
        ok = any(x in a for x in exp)
        detail = f"contains_any:{exp}"
    elif ct == "contains_all":
        ok = all(x in a for x in exp)
        detail = f"contains_all:{exp}"
    elif ct == "json_keys":
        try:
            # allow fenced json
            m = re.search(r"\{[\s\S]*\}", a)
            obj = json.loads(m.group(0) if m else a)
            keys = exp.get("keys", [])
            ok = all(k in obj for k in keys)
            detail = f"json_keys:{keys}"
        except Exception as e:
            ok = False
            detail = f"json_parse_error:{e}"
    elif ct == "min_lines_numbered":
        lines = [ln for ln in a.splitlines() if re.match(r"^\s*\d+[\.\)、]", ln)]
        ok = len(lines) >= int(exp.get("min", 1))
        detail = f"numbered_lines:{len(lines)}"
    elif ct == "rubric":
        return {
            "id": q["id"],
            "machine_checkable": False,
            "score": None,
            "status": "未测试" if answer == "" else "需人工/二次评审",
            "rubrics": q.get("rubrics", []),
            "detail": "rubric",
        }
    else:
        detail = f"unknown_check:{ct}"
    return {
        "id": q["id"],
        "area": q["area"],
        "machine_checkable": q.get("machine_checkable", False),
        "passed": ok,
        "score": 1.0 if ok else 0.0,
        "status": "已评分" if q.get("machine_checkable") else "需人工/二次评审",
        "detail": detail,
    }


def score_quick60(answers: dict[str, str]) -> dict[str, Any]:
    """answers: question_id -> model answer text"""
    results = []
    by_area: dict[str, list[float]] = {}
    for q in QUICK60["questions"]:
        ans = answers.get(q["id"], "")
        r = check_answer(q, ans)
        results.append(r)
        if r.get("score") is not None and r.get("machine_checkable"):
            by_area.setdefault(q["area"], []).append(float(r["score"]))
    area_raw = {k: (sum(v) / len(v) if v else None) for k, v in by_area.items()}
    machine = [r for r in results if r.get("machine_checkable") and r.get("score") is not None]
    overall = sum(r["score"] for r in machine) / len(machine) if machine else None
    return {
        "benchmark": "quick60-v1",
        "scheme": SCHEME["schema_version"],
        "evidence_label": "已实际执行" if answers else "尚未验证",
        "n_machine_scored": len(machine),
        "n_total": len(results),
        "machine_accuracy": overall,
        "area_raw": area_raw,
        "items": results,
        "note": "本结果仅为 quick60 机评原始准确率，不是 100 分制综合分；综合分需工程/商业分项实测后组装。",
    }


def assemble_composite(partial: dict[str, Any], license_ok: bool) -> dict[str, Any]:
    """将已测分项装入 100 分制；缺失标未测试。禁止编造。"""
    if not license_ok:
        return {
            "eligible": False,
            "reason": "许可证门禁未通过",
            "total": None,
            "evidence_label": "静态代码审计/厂商公开数据",
        }
    parts_out = {}
    raw = {}
    total = 0.0
    max_known = 0.0
    for part_name, part in SCHEME["parts"].items():
        parts_out[part_name] = {}
        for item, weight in part["items"].items():
            val = partial.get(item)
            raw[item] = val if val is not None else "未测试"
            if val is None:
                parts_out[part_name][item] = "未测试"
            else:
                parts_out[part_name][item] = float(val)
                total += float(val)
                max_known += weight
    return {
        "eligible": True,
        "scheme": SCHEME["schema_version"],
        "total_scored_so_far": total,
        "max_of_scored_items": max_known,
        "total_if_all_tested": SCHEME["total"],
        "parts": parts_out,
        "raw_unweighted": raw,
        "evidence_label": "禁止用推测补齐；仅含已测项",
    }


if __name__ == "__main__":
    # self-check with empty answers
    print(json.dumps(score_quick60({}), ensure_ascii=False, indent=2)[:500])
