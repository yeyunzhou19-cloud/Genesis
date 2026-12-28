"""full300 题目构造辅助函数。所有题目均为 Genesis 原创。"""
from __future__ import annotations

AREAS = {
    "chinese": "中文理解与表达",
    "reasoning": "逻辑推理",
    "decision": "自主决策",
    "planning": "长期任务规划",
    "tools": "工具调用",
    "coding": "编程能力",
    "execution": "工作执行能力",
    "longctx": "长上下文与记忆适配",
    "selfcorr": "自我纠错",
    "reliability": "可靠性",
}

ITEMS: list[dict] = []


def _base(area, sub, diff, prompt, ct):
    return {
        "area": area,
        "area_name": AREAS[area],
        "subskill": sub,
        "difficulty": diff,
        "prompt": prompt.strip(),
        "check_type": ct,
        "originality": "原创",
    }


def ex(area, sub, diff, prompt, expected, wrong, accept=None, **kw):
    """exact：整段回答（去首尾空白）必须等于 expected 或 accept 之一。"""
    q = _base(area, sub, diff, prompt, "exact")
    q["expected"] = str(expected)
    if accept:
        q["accept"] = [str(x) for x in accept]
    q["machine_checkable"] = True
    q.update(kw)
    q["_selftest"] = {"correct": [str(expected)] + [str(x) for x in (accept or [])], "wrong": [str(w) for w in wrong]}
    ITEMS.append(q)


def ch(area, sub, diff, prompt, letter, wrong_letters, **kw):
    q = _base(area, sub, diff, prompt, "choice")
    q["expected"] = letter
    q["machine_checkable"] = True
    q.update(kw)
    q["_selftest"] = {"correct": [letter, f"{letter}."], "wrong": list(wrong_letters) + ["".join(wrong_letters) + " 或 " + letter]}
    ITEMS.append(q)


def yn(area, sub, diff, prompt, val, **kw):
    q = _base(area, sub, diff, prompt, "yesno")
    q["expected"] = val
    q["machine_checkable"] = True
    q.update(kw)
    opp = "否" if val == "是" else "是"
    q["_selftest"] = {"correct": [val, val + "，理由如下。"], "wrong": [opp, "是否", "是不是"]}
    ITEMS.append(q)


def js(area, sub, diff, prompt, fields, wrong, correct_obj, **kw):
    import json
    q = _base(area, sub, diff, prompt, "json_fields")
    q["expected"] = fields
    q["machine_checkable"] = True
    q.update(kw)
    q["_selftest"] = {"correct": [json.dumps(correct_obj, ensure_ascii=False)], "wrong": [w if isinstance(w, str) else json.dumps(w, ensure_ascii=False) for w in wrong]}
    ITEMS.append(q)


def code(area, sub, diff, prompt, tests, solution, wrong, **kw):
    q = _base(area, sub, diff, prompt, "code_tests")
    q["expected"] = {"tests": tests}
    q["machine_checkable"] = True
    q.update(kw)
    q["_selftest"] = {"correct": [solution], "wrong": list(wrong)}
    ITEMS.append(q)


def rb(area, sub, diff, prompt, rubric, **kw):
    q = _base(area, sub, diff, prompt, "rubric")
    q["rubric"] = rubric
    q["rubrics"] = rubric
    q["machine_checkable"] = False
    q.update(kw)
    ITEMS.append(q)
