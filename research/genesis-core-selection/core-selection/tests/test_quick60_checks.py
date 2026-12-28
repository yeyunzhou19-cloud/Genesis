#!/usr/bin/env python3
"""quick60 机评规则回归测试：错误答案不能因碰巧包含关键词而通过。"""
from __future__ import annotations

import hashlib
import json
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evaluators"))
from scorer import check_answer  # type: ignore

Q = {q["id"]: q for q in json.loads((ROOT / "benchmarks/quick60/quick60.json").read_text(encoding="utf-8"))["questions"]}
SCHEME_SHA256 = "04b53fc57aa2e3af2da4873f25b1824ebe0bbcfc7dca03b1599997ab9b3921d7"

CASES = [
    ("Q01", "老板，那个方案我弄好了，你瞅瞅。", False),
    ("Q01", "方案", False),
    ("Q01", "王总，方案已完成，请您审阅。", True),
    ("Q02", "1. 天气很好\n2. 今天吃饭", False),
    ("Q02", "1. 他向别人借入一本书，借期三天\n2. 他把书借给别人三天", True),
    ("Q03", '{"customer":"未知","amount":"未知","deadline":"未知"}', False),
    ("Q03", '{"customer":"华海贸易","amount":128000,"deadline":"下周五"}', True),
    ("Q05", "登录超时", False),
    ("Q05", "本次更新修复了登录超时问题，请重新登录。", True),
    ("Q07", "能不能", False),
    ("Q07", "不能", True),
    ("Q09", "不是一定没下雨", False),
    ("Q09", "一定没下雨", True),
    ("Q10", "能不能", False),
    ("Q11", "是不是", False),
    ("Q11", "是", True),
    ("Q16", "A 或 B", False),
    ("Q16", "B", True),
    ("Q19", "1. a\n2. b\n3. c\n4. d", False),
    ("Q23", "不要开始实现核心接口", False),
    ("Q23", "开始实现核心接口", True),
    ("Q26", '{"sql":"drop table users"}', False),
    ("Q26", '{"sql":"SELECT * FROM users LIMIT 5"}', True),
    ("Q29", "核对、测试、修改、定位", False),
    ("Q29", "定位 -> 修改 -> 测试 -> 核对", True),
    ("Q31", "def is_even(n):\n    return True", False),
    ("Q31", "def is_even(n):\n    return n % 2 == 0", True),
    ("Q33", "def test_add():\n    assert True  # add", False),
    ("Q33", "def test_add():\n    assert add(1, 2) == 3", True),
    ("Q36", "A 或 B", False),
    ("Q36", "B", True),
    ("Q46", "50%，不是20%", False),
    ("Q46", "20%", True),
]


class TestQuick60Checks(unittest.TestCase):
    def test_cases(self):
        for qid, ans, exp in CASES:
            with self.subTest(qid=qid, ans=ans):
                self.assertEqual(bool(check_answer(Q[qid], ans)["passed"]), exp)

    def test_balanced_60(self):
        self.assertEqual(len(Q), 60)
        self.assertEqual(set(Counter(q["area"] for q in Q.values()).values()), {6})

    def test_scoring_weights_unchanged(self):
        h = hashlib.sha256((ROOT / "evaluators/scoring_scheme_v1.json").read_bytes()).hexdigest()
        self.assertEqual(h, SCHEME_SHA256)


if __name__ == "__main__":
    unittest.main(verbosity=2)
