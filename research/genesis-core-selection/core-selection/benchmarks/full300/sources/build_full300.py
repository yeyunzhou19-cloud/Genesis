#!/usr/bin/env python3
"""从 build/a_*.py 生成 full300.json 与 full300_selftest.json。

用法（在 core-selection 目录下）：
    python3 benchmarks/full300/sources/build_full300.py
"""
from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402

MODULES = ["a_chinese", "a_reasoning", "a_decision", "a_planning", "a_tools",
           "a_coding", "a_execution", "a_longctx", "a_selfcorr", "a_reliability"]


def main() -> None:
    for m in MODULES:
        importlib.import_module(m)
    questions, selftest = [], {}
    counters: dict[str, int] = {}
    order = list(common.AREAS)
    items = sorted(common.ITEMS, key=lambda q: order.index(q["area"]))
    for q in items:
        q = dict(q)
        st = q.pop("_selftest", None)
        counters[q["area"]] = counters.get(q["area"], 0) + 1
        qid = f"FB-{q['area']}-{counters[q['area']]:03d}"
        q = {"id": qid, **q}
        questions.append(q)
        if st:
            selftest[qid] = st
    out = {
        "name": "Genesis Core Full Benchmark V1",
        "version": "full300-v1",
        "status": "题集已构建；尚未对任何候选模型运行",
        "originality": "原创",
        "originality_note": "全部题目由 Genesis Core 选型工程原创编写，未复制受版权或许可证限制的公开评测题（如 MMLU、C-Eval、GSM8K、HumanEval 等）原文。",
        "evidence_label": "题集构建：已实际执行；模型作答：尚未验证",
        "model_runs": "尚未对任何候选模型运行",
        "count": len(questions),
        "areas": [{"id": k, "name": v} for k, v in common.AREAS.items()],
        "relation_to_quick60": "与 benchmarks/quick60/quick60.json 相互独立；quick60 不计入本文件。",
        "relation_to_partial": "full300_partial.json 为早期 20 道起步题，保留作历史记录，不计入本文件。",
        "checker": "evaluators/full300_checker.py",
        "questions": questions,
    }
    (HERE.parent / "full300.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    st_out = {
        "note": "评分器自测样例：correct 中每个回答应通过，wrong 中每个回答应不通过。仅用于验证检查规则，不是模型作答。",
        "items": selftest,
    }
    (HERE.parent / "full300_selftest.json").write_text(json.dumps(st_out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(questions)} questions, {len(selftest)} selftest entries")


if __name__ == "__main__":
    main()
