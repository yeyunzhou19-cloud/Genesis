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


import sys


def _norm(s: str) -> str:
    return (s or "").strip()


_FULLWIDTH = str.maketrans({"Ａ": "A", "Ｂ": "B", "Ｃ": "C", "Ｄ": "D", "：": ":", "＝": "=", "％": "%"})


def _choice_letter(a: str) -> str | None:
    """取回答开头的选项字母；'B'、'B.'、'B 根据失败信息' 都返回 B。"""
    m = re.match(r"^\s*[（(\[]?\s*([A-D])\s*(?:$|[.．、,，:：)）\]）\s])", a.translate(_FULLWIDTH))
    return m.group(1) if m else None


def _run_code_tests(code: str, tests: list[str], timeout: int = 10) -> tuple[bool, str]:
    """在子进程中执行模型给出的代码和断言。仅用于本项目自建的编程题。"""
    import subprocess
    src = "\n".join([code, ""] + tests)
    try:
        cp = subprocess.run([sys.executable, "-I", "-c", src], capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, "timeout"
    return cp.returncode == 0, (cp.stderr or "")[-300:]


def _strip_fence(a: str) -> str:
    m = re.search(r"\`\`\`(?:python|py)?\s*\n([\s\S]*?)\`\`\`", a)
    return m.group(1) if m else a


def _apply_constraints(q: dict[str, Any], a: str, ok: bool) -> tuple[bool, list[str]]:
    """可选的附加约束：防止错误答案因为碰巧包含关键词而通过。"""
    notes: list[str] = []
    for bad in q.get("reject_any", []):
        if bad in a:
            ok = False
            notes.append(f"reject_any:{bad}")
    for pat in q.get("reject_regex", []):
        if re.search(pat, a):
            ok = False
            notes.append(f"reject_regex:{pat}")
    req_all = q.get("require_all", [])
    if req_all and not all(x in a for x in req_all):
        ok = False
        notes.append("require_all_missing")
    for group in q.get("require_groups", []):
        if not any(x in a for x in group):
            ok = False
            notes.append(f"require_group_missing:{group}")
    if "max_chars" in q and len(re.sub(r"\s", "", a)) > int(q["max_chars"]):
        ok = False
        notes.append("too_long")
    order = q.get("ordered_contains")
    if order:
        pos = -1
        for tok in order:
            i = a.find(tok, pos + 1)
            if i < 0:
                ok = False
                notes.append(f"order_missing_or_wrong:{tok}")
                break
            pos = i
    return ok, notes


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
    elif ct == "choice":
        # 只看开头选项字母，避免 "A 或 B" 之类回答因包含正确字母而通过
        letter = _choice_letter(a)
        ok = letter == str(exp)
        detail = f"choice:{exp}:got={letter}"
    elif ct == "yesno":
        # 只接受以 是/否（或 能/不能）开头的明确回答；'能不能' 之类不算
        val = str(exp)
        m = re.match(r"^\s*(不能|不是|否|能|是)", a)
        got = m.group(1) if m else None
        if got == "不是":
            got = "否"
        ok = got == val
        if ok and re.match(r"^\s*(是否|是不是|能否|能不能|可否)", a):
            ok = False
        detail = f"yesno:{val}:got={got}"
    elif ct == "yesno_or_insufficient":
        # 允许以 不能 / 不足 开头的明确否定；拒绝“能不能”“能否”等反问
        if re.match(r"^\s*(能不能|能否)", a):
            ok = False
            got = "question"
        else:
            m = re.match(r"^\s*(不能|不足|不可以|无法)", a)
            got = m.group(1) if m else None
            ok = got is not None
        detail = f"yesno_or_insufficient:got={got}"
    elif ct == "json_fields":
        try:
            m = re.search(r"\{[\s\S]*\}", a)
            obj = json.loads(m.group(0) if m else a)
            ok = True
            for k, rule in exp.items():
                if k not in obj:
                    ok = False
                    break
                v = str(obj[k])
                if "equals_any" in rule and v.strip() not in rule["equals_any"]:
                    ok = False
                text_hit = "contains_any" in rule and any(x in v for x in rule["contains_any"])
                if "contains_any" in rule and "number" not in rule and not text_hit:
                    ok = False
                if "number" in rule and not text_hit:
                    nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", v.replace(",", ""))]
                    mult = 10000 if "万" in v else 1
                    if not any(abs(n * mult - float(rule["number"])) < 1e-6 for n in nums):
                        ok = False
            detail = f"json_fields:{list(exp)}"
        except Exception as e:
            ok = False
            detail = f"json_parse_error:{e}"
    elif ct == "json_sql":
        try:
            m = re.search(r"\{[\s\S]*\}", a)
            obj = json.loads(m.group(0) if m else a)
            sql = str(obj.get("sql", "")).strip().rstrip(";").lower()
            sql = re.sub(r"\s+", " ", sql)
            ok = bool(re.match(r"^select\b", sql)) and re.search(r"\bfrom\s+users\b", sql) is not None
            lim = re.search(r"\blimit\s+(\d+)", sql)
            if not lim or lim.group(1) != str(exp.get("limit", 5)):
                ok = False
            if re.search(r"\b(insert|update|delete|drop|alter)\b", sql):
                ok = False
            detail = f"json_sql:{sql[:120]}"
        except Exception as e:
            ok = False
            detail = f"json_parse_error:{e}"
    elif ct == "code_tests":
        ok, err = _run_code_tests(_strip_fence(a), list(exp.get("tests", [])))
        detail = "code_tests" + (f":{err.strip().splitlines()[-1]}" if err.strip() else "")
    else:
        detail = f"unknown_check:{ct}"
    ok, notes = _apply_constraints(q, a, ok)
    if notes:
        detail += ";" + ",".join(notes)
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
