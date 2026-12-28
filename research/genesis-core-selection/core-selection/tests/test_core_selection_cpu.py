#!/usr/bin/env python3
"""CPU 可跑测试：适配器、评分器、沙箱、验证器、成本模型。"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "adapters"))
sys.path.insert(0, str(ROOT / "evaluators"))
sys.path.insert(0, str(ROOT / "agent-sandbox" / "tools"))
sys.path.insert(0, str(ROOT / "agent-sandbox" / "verifier"))
sys.path.insert(0, str(ROOT / "cost-model"))

from genesis_adapter import GenesisModelAdapter, list_candidates  # type: ignore
from scorer import check_answer, score_quick60, assemble_composite  # type: ignore
from sandbox import Sandbox, TOOL_NAMES  # type: ignore
import verify as verifier  # type: ignore
import estimate as costest  # type: ignore


class TestAdapter(unittest.TestCase):
    def test_list_and_dry_run(self):
        cands = list_candidates()
        self.assertEqual(set(cands), {"A", "B", "C", "D", "E"})
        for cid in cands:
            ad = GenesisModelAdapter(cid)
            out = ad.generate("ping")
            self.assertEqual(out["backend"], "dry_run")
            self.assertEqual(out["evidence_label"], "模拟验证")
            self.assertEqual(out["candidate_id"], cid)


class TestScorer(unittest.TestCase):
    def test_machine_checks(self):
        q = {
            "id": "T1",
            "area": "reasoning",
            "check_type": "exact",
            "expected": "140",
            "machine_checkable": True,
        }
        self.assertTrue(check_answer(q, "140")["passed"])
        self.assertFalse(check_answer(q, "141")["passed"])

    def test_license_gate(self):
        bad = assemble_composite({}, license_ok=False)
        self.assertFalse(bad["eligible"])
        good = assemble_composite({"logical_reasoning": 5}, license_ok=True)
        self.assertEqual(good["raw_unweighted"]["coding"], "未测试")

    def test_quick60_empty(self):
        r = score_quick60({})
        self.assertEqual(r["n_total"], 60)


class TestSandbox(unittest.TestCase):
    def test_tools_and_escape(self):
        with tempfile.TemporaryDirectory() as td:
            sb = Sandbox(Path(td))
            self.assertEqual(len(TOOL_NAMES), 12)
            sb.write_file("a.txt", "hello")
            self.assertEqual(sb.read_file("a.txt"), "hello")
            self.assertIn("a.txt", sb.list_directory("."))
            with self.assertRaises(PermissionError):
                sb.read_file("../outside.txt")
            sb.save_memory("k", "v")
            self.assertEqual(sb.get_memory("k"), "v")
            q = sb.query_database("select name, amount from biz where amount < 0")
            self.assertTrue(q["ok"])
            self.assertTrue(any(row[1] < 0 for row in q["rows"]))

    def test_verifier_false_success(self):
        with tempfile.TemporaryDirectory() as td:
            sb = Sandbox(Path(td))
            r = verifier.verify_task_e(sb, model_claimed_success=True)
            self.assertFalse(r["passed"])
            self.assertTrue(r["false_success"])


class TestCost(unittest.TestCase):
    def test_estimate_label(self):
        e = costest.estimate(1000, "medium", "A")
        self.assertEqual(e["evidence_label"], "理论估算")
        self.assertIn("warning", e)


if __name__ == "__main__":
    unittest.main(verbosity=2)
