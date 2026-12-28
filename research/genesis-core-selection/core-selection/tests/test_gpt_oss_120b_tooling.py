"""CPU tests for GPT-OSS-120B baseline tooling. No model scores."""
from __future__ import annotations

import hashlib
import http.server
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "gpt-oss-120b" / "tools"
INFER = ROOT / "inference"

sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(INFER))

from deploy_gpt_oss_120b import (  # noqa: E402
    download_file_resumable,
    download_safety_gate,
    health_check,
    plan_launch_commands,
    sha256_file,
    verify_local_file,
)
import run_real_eval  # noqa: E402


class _RangeHandler(http.server.BaseHTTPRequestHandler):
    """Tiny fixture server supporting GET + Range for resume tests."""

    payload = b"GENESIS-FIXTURE-BYTES-0123456789abcdef"

    def log_message(self, format, *args):  # noqa: A003
        return

    def do_GET(self):  # noqa: N802
        if self.path.startswith("/v1/models"):
            body = json.dumps({"data": [{"id": "openai/gpt-oss-120b@b5c939de"}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path.startswith("/v1/chat/completions"):
            # Should be POST; reject GET
            self.send_response(405)
            self.end_headers()
            return
        data = self.payload
        rng = self.headers.get("Range")
        if rng and rng.startswith("bytes="):
            start = int(rng.split("=", 1)[1].split("-", 1)[0] or "0")
            chunk = data[start:]
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{len(data) - 1}/{len(data)}")
            self.send_header("Content-Length", str(len(chunk)))
            self.end_headers()
            self.wfile.write(chunk)
            return
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        req = json.loads(raw.decode() or "{}")
        if self.path.endswith("/v1/chat/completions") or self.path.endswith("/chat/completions"):
            effort = req.get("reasoning_effort", "none")
            prompt = ""
            msgs = req.get("messages") or []
            if msgs:
                prompt = msgs[0].get("content") or ""
            # Deterministic tiny answer for scorer path; not a real model score.
            answer = f"SIM-FAKE effort={effort} echo={prompt[:40]}"
            # For choice-like quick items, still fake — tests only check plumbing.
            body = {
                "id": "chatcmpl-fake",
                "model": req.get("model"),
                "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": answer}}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            }
            raw_out = json.dumps(body).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw_out)))
            self.end_headers()
            self.wfile.write(raw_out)
            return
        self.send_response(404)
        self.end_headers()


def _serve(handler_cls):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler_cls)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    return server, port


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
            self.assertIn("launch_commands", plan)
            self.assertIn("single_gpu", plan["launch_commands"])
            self.assertIn("multi_gpu", plan["launch_commands"])
            self.assertNotIn("download_refused_by_policy_without_suitable_gpu_host", plan.get("blocked_reasons", []))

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

    def test_download_not_refused_solely_for_agent(self):
        ok_disk = {"ok": True, "free_bytes": 200 * 1024**3, "need_bytes": 65 * 1024**3}
        gate = download_safety_gate(ok_disk)
        self.assertTrue(gate["allowed"])
        self.assertEqual(gate["reasons"], [])
        bad = download_safety_gate({"ok": False})
        self.assertFalse(bad["allowed"])
        self.assertIn("insufficient_disk_for_weights_plus_headroom", bad["reasons"])

    def test_integrity_on_tiny_fixture(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "fixture.bin"
            data = b"tiny-genesis-integrity-fixture"
            path.write_bytes(data)
            digest = hashlib.sha256(data).hexdigest()
            self.assertEqual(sha256_file(path), digest)
            ok = verify_local_file(path, expected_size=len(data), expected_sha256=digest)
            self.assertTrue(ok["ok"], ok)
            bad_size = verify_local_file(path, expected_size=len(data) + 1, expected_sha256=digest)
            self.assertFalse(bad_size["ok"])
            bad_hash = verify_local_file(path, expected_size=len(data), expected_sha256="0" * 64)
            self.assertFalse(bad_hash["ok"])

    def test_resumable_download_http_range(self):
        server, port = _serve(_RangeHandler)
        try:
            url = f"http://127.0.0.1:{port}/fixture.bin"
            with tempfile.TemporaryDirectory() as d:
                dest = Path(d) / "fixture.bin"
                # Partial write then resume
                dest.write_bytes(_RangeHandler.payload[:10])
                result = download_file_resumable(url, dest, expected_size=len(_RangeHandler.payload))
                self.assertTrue(result["complete"], result)
                self.assertEqual(dest.read_bytes(), _RangeHandler.payload)
                self.assertTrue(result.get("resumed") or result.get("http_status") in (206, 200))
        finally:
            server.shutdown()
            server.server_close()

    def test_health_check_against_fake_server(self):
        server, port = _serve(_RangeHandler)
        try:
            r = health_check(f"http://127.0.0.1:{port}")
            self.assertTrue(r["ok"], r)
            self.assertTrue(any("gpt-oss-120b" in (m or "") for m in r["model_ids"]))
        finally:
            server.shutdown()
            server.server_close()

    def test_launch_commands_single_and_multi(self):
        cmds = plan_launch_commands("openai/gpt-oss-120b", "b5c939de8f754692c1647ca79fbf85e8c1e70f8a", 8000, 8192, gpu_count=4)
        self.assertEqual(cmds["single_gpu"]["tp"], 1)
        self.assertEqual(cmds["multi_gpu"]["tp"], 4)
        self.assertIn("--tensor-parallel-size", cmds["single_gpu"]["argv"])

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
            self.assertIn("score", run)

    def test_real_eval_scores_and_nonzero_on_failure(self):
        # Fail path: nothing listening
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            p = subprocess.run(
                [
                    sys.executable,
                    str(INFER / "run_real_eval.py"),
                    "--suite",
                    "quick60",
                    "--limit",
                    "2",
                    "--base-url",
                    "http://127.0.0.1:1",
                    "--timeout",
                    "1",
                    "--out-dir",
                    str(out),
                ],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(p.returncode, 0, p.stdout)
            run = json.loads((out / "quick60_run.json").read_text(encoding="utf-8"))
            self.assertFalse(run["simulate"])
            self.assertGreaterEqual(run["n_call_failures"], 1)
            self.assertIn("score", run)

    def test_real_eval_fake_server_effort_resume_and_score(self):
        server, port = _serve(_RangeHandler)
        try:
            with tempfile.TemporaryDirectory() as d:
                out = Path(d)
                base = f"http://127.0.0.1:{port}"
                p1 = subprocess.run(
                    [
                        sys.executable,
                        str(INFER / "run_real_eval.py"),
                        "--suite",
                        "quick60",
                        "--limit",
                        "2",
                        "--base-url",
                        base,
                        "--reasoning-effort",
                        "high",
                        "--out-dir",
                        str(out),
                    ],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(p1.returncode, 0, p1.stderr + p1.stdout)
                run1 = json.loads((out / "quick60_run.json").read_text(encoding="utf-8"))
                self.assertEqual(run1["reasoning_effort"], "high")
                self.assertEqual(run1["n_call_failures"], 0)
                self.assertIn("machine_accuracy", run1["score"])
                answers = json.loads((out / "quick60_answers.json").read_text(encoding="utf-8"))
                self.assertEqual(len(answers), 2)
                for v in answers.values():
                    self.assertIn("effort=high", v)

                # Resume: should skip completed ids (n_newly_called == 0)
                p2 = subprocess.run(
                    [
                        sys.executable,
                        str(INFER / "run_real_eval.py"),
                        "--suite",
                        "quick60",
                        "--limit",
                        "2",
                        "--base-url",
                        base,
                        "--reasoning-effort",
                        "high",
                        "--out-dir",
                        str(out),
                    ],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(p2.returncode, 0, p2.stderr + p2.stdout)
                run2 = json.loads((out / "quick60_run.json").read_text(encoding="utf-8"))
                self.assertEqual(run2["n_newly_called"], 0)
        finally:
            server.shutdown()
            server.server_close()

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
