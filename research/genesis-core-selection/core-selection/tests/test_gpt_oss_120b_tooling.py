"""CPU tests for GPT-OSS-120B baseline tooling. No model scores."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "gpt-oss-120b" / "tools"
INFER = ROOT / "inference"


class Tooling(unittest.TestCase):
    def test_detect_hardware_runs(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "hw.json"
            p = subprocess.run(
                [sys.executable, str(TOOLS / "detect_hardware.py"), "--machine-label", "test-box", "--out", str(out)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(p.returncode, 0, p.stderr)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(data["machine_label"], "test-box")
            self.assertIn("disks", data)

    def test_deploy_plan_dry_run(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "plan.json"
            p = subprocess.run(
                [
                    sys.executable,
                    str(TOOLS / "deploy_gpt_oss_120b.py"),
                    "--machine-label",
                    "test-box",
                    "--out",
                    str(out),
                ],
                capture_output=True,
                text=True,
                cwd=d,
            )
            self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
            plan = json.loads(out.read_text(encoding="utf-8"))
            self.assertIn("vllm_command", plan)
            self.assertEqual(plan["checklist"]["pinned_revision"], "b5c939de8f754692c1647ca79fbf85e8c1e70f8a")

    def test_deploy_refuses_20b_without_flag(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "plan.json"
            p = subprocess.run(
                [
                    sys.executable,
                    str(TOOLS / "deploy_gpt_oss_120b.py"),
                    "--model",
                    "openai/gpt-oss-20b",
                    "--out",
                    str(out),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(p.returncode, 2)

    def test_posttrain_checklist(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "c.json"
            p = subprocess.run(
                [sys.executable, str(TOOLS / "posttrain_compat_check.py"), "--out", str(out)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(p.returncode, 0, p.stderr)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertFalse(data["training_started"])
            self.assertGreaterEqual(len(data["checklist"]), 5)

    def test_real_eval_simulate_labeled(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            p = subprocess.run(
                [
                    sys.executable,
                    str(INFER / "run_real_eval.py"),
                    "--suite",
                    "quick60",
                    "--simulate",
                    "--limit",
                    "3",
                    "--out-dir",
                    str(out),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
            run = json.loads((out / "quick60_run.simulated.json").read_text(encoding="utf-8"))
            self.assertTrue(run["simulate"])
            self.assertEqual(run["evidence_label"], "模拟验证")

    def test_server_script_dry_run(self):
        p = subprocess.run(
            ["bash", str(INFER / "run_openai_server.sh")],
            capture_output=True,
            text=True,
            env={**dict(**{k: v for k, v in __import__("os").environ.items()}), "DRY_RUN": "1"},
        )
        self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
        self.assertIn("gpt-oss-120b", p.stdout)
        self.assertIn("DRY_RUN=1", p.stdout)


if __name__ == "__main__":
    unittest.main()
