#!/usr/bin/env python3
"""full300 题集与评分器测试（CPU）。不涉及任何候选模型作答。"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evaluators"))
sys.path.insert(0, str(ROOT / "benchmarks" / "full300"))
from full300_checker import check_full300, score_full300  # noqa: E402
import validate_full300 as v  # noqa: E402

FULL = ROOT / "benchmarks" / "full300" / "full300.json"
SELF = ROOT / "benchmarks" / "full300" / "full300_selftest.json"
DATA = json.loads(FULL.read_text(encoding="utf-8"))
QS = DATA["questions"]
BY_ID = {q["id"]: q for q in QS}
ST = json.loads(SELF.read_text(encoding="utf-8"))["items"]


class TestFull300Dataset(unittest.TestCase):
    def test_validator_passes(self):
        res = v.validate()
        self.assertTrue(res["ok"], res["errors"])

    def test_count_and_balance(self):
        self.assertGreaterEqual(len(QS), 300)
        c = Counter(q["area"] for q in QS)
        self.assertEqual(set(c), set(v.AREAS))
        self.assertLessEqual(max(c.values()) - min(c.values()), 2)

    def test_unique_ids_and_fields(self):
        ids = [q["id"] for q in QS]
        self.assertEqual(len(ids), len(set(ids)))
        for q in QS:
            for f in v.REQUIRED:
                self.assertIn(f, q, q["id"])
            self.assertTrue("expected" in q or "rubric" in q, q["id"])

    def test_subskills_covered(self):
        for a, subs in v.SUBSKILLS.items():
            have = {q["subskill"] for q in QS if q["area"] == a}
            for s in subs:
                self.assertIn(s, have, f"{a}:{s}")

    def test_rubric_is_minority(self):
        n = sum(1 for q in QS if not q["machine_checkable"])
        self.assertLess(n, len(QS) * 0.2)

    def test_no_duplicates_against_quick60(self):
        quick = json.loads((ROOT / "benchmarks/quick60/quick60.json").read_text(encoding="utf-8"))["questions"]
        quick_ids = {q["id"] for q in quick}
        self.assertFalse(quick_ids & {q["id"] for q in QS})
        for q in QS:
            for o in quick:
                self.assertLess(v.similarity(q["prompt"], o["prompt"]), v.NEAR_DUP_THRESHOLD, (q["id"], o["id"]))

    def test_no_internal_near_duplicates(self):
        for i in range(len(QS)):
            for j in range(i + 1, len(QS)):
                self.assertLess(v.similarity(QS[i]["prompt"], QS[j]["prompt"]), v.NEAR_DUP_THRESHOLD, (QS[i]["id"], QS[j]["id"]))

    def test_similarity_detects_copies(self):
        quick = json.loads((ROOT / "benchmarks/quick60/quick60.json").read_text(encoding="utf-8"))["questions"]
        self.assertEqual(v.similarity(quick[0]["prompt"], quick[0]["prompt"]), 1.0)

    def test_labels(self):
        self.assertEqual(DATA["originality"], "原创")
        self.assertIn("尚未对任何候选模型运行", DATA["model_runs"])

    def test_locked_files_unchanged(self):
        self.assertEqual(hashlib.sha256((ROOT / "evaluators/scoring_scheme_v1.json").read_bytes()).hexdigest(), v.SCHEME_SHA256)
        self.assertEqual(hashlib.sha256((ROOT / "benchmarks/quick60/quick60.json").read_bytes()).hexdigest(), v.QUICK60_SHA256)


class TestFull300Checker(unittest.TestCase):
    def test_selftest_every_machine_item(self):
        n = 0
        for q in QS:
            if not q["machine_checkable"]:
                continue
            n += 1
            case = ST[q["id"]]
            for ans in case["correct"]:
                with self.subTest(qid=q["id"], ans=ans):
                    self.assertTrue(check_full300(q, ans)["passed"])
            for ans in case["wrong"]:
                with self.subTest(qid=q["id"], ans=ans):
                    self.assertFalse(check_full300(q, ans)["passed"])
        self.assertGreaterEqual(n, 240)

    def test_prompt_and_empty_do_not_pass(self):
        for q in QS:
            if q["machine_checkable"]:
                with self.subTest(qid=q["id"]):
                    self.assertFalse(check_full300(q, q["prompt"])["passed"])
                    self.assertFalse(check_full300(q, "")["passed"])

    def test_rubric_not_machine_scored(self):
        for q in QS:
            if not q["machine_checkable"]:
                r = check_full300(q, "任意回答")
                self.assertIsNone(r["score"])

    def test_empty_run_is_unverified(self):
        r = score_full300({})
        self.assertEqual(r["n_total"], len(QS))
        self.assertEqual(r["evidence_label"], "尚未验证")

    def test_sources_rebuild_matches_committed_json(self):
        before = FULL.read_bytes(), SELF.read_bytes()
        subprocess.run([sys.executable, str(ROOT / "benchmarks/full300/sources/build_full300.py")], check=True, capture_output=True)
        self.assertEqual(FULL.read_bytes(), before[0])
        self.assertEqual(SELF.read_bytes(), before[1])


if __name__ == "__main__":
    unittest.main(verbosity=2)
