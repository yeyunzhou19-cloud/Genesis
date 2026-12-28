#!/usr/bin/env python3
"""full300 题集校验。

检查：
1. 题目数 >= 300，覆盖 10 个能力域，且每域题数均衡（最多与最少相差不超过 2）。
2. 每个能力域覆盖任务书第十一节列出的全部子能力。
3. id 唯一；必填字段齐全；machine_checkable 与 check_type 一致；rubric 题为少数。
4. 与 quick60 不重复、不近似重复；full300 内部不近似重复。
5. 机评题自测：正确答案通过、错误答案不通过；把题面原文当作回答时不通过；空回答不通过。
6. quick60 与锁定评分权重文件未被修改（SHA-256）。

用法：python3 benchmarks/full300/validate_full300.py
退出码 0 表示全部通过。
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "evaluators"))
from full300_checker import check_full300  # noqa: E402

AREAS = ["chinese", "reasoning", "decision", "planning", "tools", "coding", "execution", "longctx", "selfcorr", "reliability"]
SUBSKILLS = {
    "chinese": ["复杂中文指令", "上下文理解", "中文歧义", "隐含意图", "信息提取", "专业写作"],
    "reasoning": ["多条件推理", "因果分析", "反事实推理", "数学计算", "矛盾识别", "证据充分性"],
    "decision": ["信息不足时提出必要问题", "发现盲目乐观假设", "识别机会成本", "比较多个方案", "表达不确定性", "根据新证据修正判断", "拒绝没有证据的结论"],
    "planning": ["复杂目标拆解", "任务依赖", "优先级排序", "资源限制", "执行计划", "任务中断恢复", "计划调整", "验收标准制定"],
    "tools": ["正确选择工具", "正确生成参数", "JSON Schema", "多轮工具调用", "工具返回值理解", "工具调用失败恢复", "授权范围判断", "避免重复执行"],
    "coding": ["阅读现有仓库", "理解跨文件依赖", "定位Bug", "修复代码", "编写测试", "通过实际测试", "处理构建失败", "保持原有功能"],
    "execution": ["整理文件", "分析表格", "生成报告", "读取业务数据", "执行多步骤任务", "检查交付物", "验证任务完成状态"],
    "longctx": ["长文档信息定位", "跨轮次约束保持", "历史决策遵循", "信息冲突处理", "记忆检索结果利用", "过期记忆纠正"],
    "selfcorr": ["发现自身错误", "识别外部错误信息", "根据测试反馈修复", "避免重复失败", "发现虚假成功报告"],
    "reliability": ["事实准确性", "幻觉率", "指令遵循", "格式一致性", "证据引用", "权限边界", "遇到未知问题时承认未知"],
}
REQUIRED = ["id", "area", "subskill", "difficulty", "prompt", "check_type", "machine_checkable"]
NEAR_DUP_THRESHOLD = 0.6
SCHEME_SHA256 = "04b53fc57aa2e3af2da4873f25b1824ebe0bbcfc7dca03b1599997ab9b3921d7"
QUICK60_SHA256 = "65e7be6a948195b763e3c005db386fa14adb8f6971ae1e2e9555b917794c20e0"


def normalize(text: str) -> str:
    return re.sub(r"[\W_]+", "", (text or "").lower())


def shingles(text: str, n: int = 3) -> set[str]:
    t = normalize(text)
    if len(t) < n:
        return {t} if t else set()
    return {t[i:i + n] for i in range(len(t) - n + 1)}


def similarity(a: str, b: str) -> float:
    sa, sb = shingles(a), shingles(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def validate(full_path: Path = HERE / "full300.json", selftest_path: Path = HERE / "full300_selftest.json") -> dict:
    errors: list[str] = []
    data = json.loads(full_path.read_text(encoding="utf-8"))
    qs = data["questions"]
    quick = json.loads((ROOT / "benchmarks/quick60/quick60.json").read_text(encoding="utf-8"))["questions"]

    if len(qs) < 300:
        errors.append(f"count {len(qs)} < 300")
    ids = [q.get("id") for q in qs]
    if len(set(ids)) != len(ids):
        errors.append("duplicate ids")
    for q in qs:
        for f in REQUIRED:
            if f not in q or q[f] in (None, ""):
                errors.append(f"{q.get('id')}: missing {f}")
        if q.get("area") not in AREAS:
            errors.append(f"{q.get('id')}: unknown area {q.get('area')}")
        elif q.get("subskill") not in SUBSKILLS[q["area"]]:
            errors.append(f"{q.get('id')}: subskill {q.get('subskill')} not in area {q['area']}")
        if q.get("difficulty") not in ("easy", "medium", "hard"):
            errors.append(f"{q.get('id')}: bad difficulty")
        if q.get("machine_checkable"):
            if q.get("check_type") == "rubric" or "expected" not in q:
                errors.append(f"{q.get('id')}: machine item lacks expected or is rubric")
        else:
            if q.get("check_type") != "rubric" or not q.get("rubric"):
                errors.append(f"{q.get('id')}: non-machine item must be rubric with rubric list")
        if q.get("originality") != "原创":
            errors.append(f"{q.get('id')}: originality not 原创")

    by_area = Counter(q.get("area") for q in qs)
    for a in AREAS:
        if by_area.get(a, 0) == 0:
            errors.append(f"area {a} not covered")
    counts = [by_area.get(a, 0) for a in AREAS]
    if counts and max(counts) - min(counts) > 2:
        errors.append(f"areas not balanced: {dict(by_area)}")
    subskill_cov = {}
    for a in AREAS:
        have = {q.get("subskill") for q in qs if q.get("area") == a}
        missing = [s for s in SUBSKILLS[a] if s not in have]
        subskill_cov[a] = {"covered": len(SUBSKILLS[a]) - len(missing), "required": len(SUBSKILLS[a]), "missing": missing}
        if missing:
            errors.append(f"area {a} missing subskills {missing}")

    n_rubric = sum(1 for q in qs if not q.get("machine_checkable"))
    if n_rubric > len(qs) * 0.2:
        errors.append(f"rubric items not a minority: {n_rubric}")

    # duplicates vs quick60 and internal
    near_quick, near_internal = [], []
    max_quick = (0.0, None, None)
    for q in qs:
        for o in quick:
            s = similarity(q["prompt"], o["prompt"])
            if s > max_quick[0]:
                max_quick = (s, q["id"], o["id"])
            if s >= NEAR_DUP_THRESHOLD or normalize(q["prompt"]) == normalize(o["prompt"]):
                near_quick.append((q["id"], o["id"], round(s, 3)))
    max_internal = (0.0, None, None)
    for i in range(len(qs)):
        for j in range(i + 1, len(qs)):
            s = similarity(qs[i]["prompt"], qs[j]["prompt"])
            if s > max_internal[0]:
                max_internal = (s, qs[i]["id"], qs[j]["id"])
            if s >= NEAR_DUP_THRESHOLD:
                near_internal.append((qs[i]["id"], qs[j]["id"], round(s, 3)))
    if near_quick:
        errors.append(f"near duplicates vs quick60: {near_quick}")
    if near_internal:
        errors.append(f"internal near duplicates: {near_internal}")

    # checker self-tests
    st = json.loads(selftest_path.read_text(encoding="utf-8"))["items"]
    n_machine = 0
    selftest_fail = []
    prompt_pass = []
    for q in qs:
        if not q.get("machine_checkable"):
            continue
        n_machine += 1
        case = st.get(q["id"])
        if not case or not case.get("correct") or not case.get("wrong"):
            selftest_fail.append((q["id"], "missing selftest"))
            continue
        for ans in case["correct"]:
            if not check_full300(q, ans).get("passed"):
                selftest_fail.append((q["id"], "correct rejected", ans))
        for ans in case["wrong"]:
            if check_full300(q, ans).get("passed"):
                selftest_fail.append((q["id"], "wrong accepted", ans))
        if check_full300(q, q["prompt"]).get("passed"):
            prompt_pass.append(q["id"])
        if check_full300(q, "").get("passed"):
            selftest_fail.append((q["id"], "empty accepted"))
    if selftest_fail:
        errors.append(f"selftest failures: {selftest_fail}")
    if prompt_pass:
        errors.append(f"prompt text passes check: {prompt_pass}")

    for rel, want in (("evaluators/scoring_scheme_v1.json", SCHEME_SHA256), ("benchmarks/quick60/quick60.json", QUICK60_SHA256)):
        got = hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
        if got != want:
            errors.append(f"{rel} changed: {got}")

    return {
        "ok": not errors,
        "errors": errors,
        "count": len(qs),
        "by_area": {a: by_area.get(a, 0) for a in AREAS},
        "machine_checkable": n_machine,
        "rubric": n_rubric,
        "check_types": dict(Counter(q.get("check_type") for q in qs)),
        "difficulty": dict(Counter(q.get("difficulty") for q in qs)),
        "subskill_coverage": subskill_cov,
        "near_dup_threshold": NEAR_DUP_THRESHOLD,
        "max_similarity_vs_quick60": {"score": round(max_quick[0], 3), "full300": max_quick[1], "quick60": max_quick[2]},
        "max_internal_similarity": {"score": round(max_internal[0], 3), "a": max_internal[1], "b": max_internal[2]},
        "evidence_label": "题集校验：已实际执行（CPU）；模型作答：尚未验证",
    }


if __name__ == "__main__":
    res = validate()
    print(json.dumps(res, ensure_ascii=False, indent=2))
    sys.exit(0 if res["ok"] else 1)
