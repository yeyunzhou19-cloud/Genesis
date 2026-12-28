#!/usr/bin/env python3
"""CPU tests for Gemma 4 31B deploy/eval tooling. No weight download. No GPU."""
from __future__ import annotations

import http.server
import json
import hashlib
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "gemma-4-31b" / "tools"
INF = ROOT / "inference"
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(INF))

from deploy_gemma_4_31b import (  # noqa: E402
    PINNED_BASE_MODEL,
    PINNED_BASE_REVISION,
    PINNED_IT_MODEL,
    PINNED_IT_REVISION,
    DEFAULT_BUDGET,
    disk_ok_for_weights,
    download_file_resumable,
    download_safety_gate,
    health_check,
    load_bundled_manifest,
    plan_launch_commands,
    resolve_variant,
    sha256_file,
    verify_local_file,
    WEIGHT_BYTES_VENDOR,
)
import run_gemma_eval  # noqa: E402
import run_real_eval  # noqa: E402


class _RangeHandler(http.server.BaseHTTPRequestHandler):
    payload = b"GENESIS-GEMMA-FIXTURE-0123456789abcdef"

    def log_message(self, format, *args):  # noqa: A003
        return

    def do_GET(self):  # noqa: N802
        if self.path.startswith("/v1/models"):
            body = json.dumps({"data": [{"id": f"{PINNED_IT_MODEL}@{PINNED_IT_REVISION}"}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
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
        self.rfile.read(length)
        body = json.dumps(
            {
                "choices": [{"message": {"role": "assistant", "content": "模拟答案"}}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1},
            }
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class TestGemmaPins(unittest.TestCase):
    def test_it_pins(self):
        self.assertEqual(PINNED_IT_MODEL, "google/gemma-4-31B-it")
        self.assertEqual(PINNED_IT_REVISION, "842da3794eaa0b77d5f08bae87a17459d91ff475")
        self.assertEqual(PINNED_BASE_MODEL, "google/gemma-4-31B")
        self.assertEqual(PINNED_BASE_REVISION, "5bbc2fb1c1b2c611d06e3d9f23c170ba21659d89")

    def test_resolve_variant(self):
        m, r, man = resolve_variant("it")
        self.assertEqual(m, PINNED_IT_MODEL)
        self.assertIn("it_842da379", man)
        m2, r2, man2 = resolve_variant("base")
        self.assertEqual(m2, PINNED_BASE_MODEL)
        self.assertIn("base_5bbc2fb1", man2)

    def test_manifest_lfs(self):
        man = load_bundled_manifest("hf_weight_manifest_it_842da379.json")
        self.assertEqual(man["revision"], PINNED_IT_REVISION)
        safes = [f for f in man["files"] if f["path"].endswith(".safetensors")]
        self.assertEqual(len(safes), 2)
        self.assertEqual(sum(f["size"] for f in safes), WEIGHT_BYTES_VENDOR)
        for f in safes:
            self.assertEqual(len(f["lfs_sha256"]), 64)

    def test_budget_separates_train(self):
        self.assertIn("尚未验证", DEFAULT_BUDGET.qlora_train_vram_gib)
        self.assertNotEqual(DEFAULT_BUDGET.inference_bf16_vram_gib, 0)


class TestIntegrityAndResume(unittest.TestCase):
    def test_sha_and_verify_fixture(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "t.bin"
            data = b"abc123-gemma"
            p.write_bytes(data)
            digest = sha256_file(p)
            self.assertEqual(digest, hashlib.sha256(data).hexdigest())
            ok = verify_local_file(p, expected_size=len(data), expected_sha256=digest)
            self.assertTrue(ok["ok"])
            bad = verify_local_file(p, expected_size=len(data), expected_sha256="0" * 64)
            self.assertFalse(bad["ok"])

    def test_resumable_range(self):
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _RangeHandler)
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            with tempfile.TemporaryDirectory() as td:
                dest = Path(td) / "part.bin"
                url = f"http://127.0.0.1:{port}/file.bin"
                # partial
                dest.write_bytes(_RangeHandler.payload[:8])
                r = download_file_resumable(url, dest, expected_size=len(_RangeHandler.payload))
                self.assertTrue(r["complete"])
                self.assertTrue(r["resumed"])
                self.assertEqual(dest.read_bytes(), _RangeHandler.payload)
        finally:
            server.shutdown()

    def test_disk_gate(self):
        too_small = disk_ok_for_weights(10 * 1024**3)
        self.assertFalse(too_small["ok"])
        gate = download_safety_gate(too_small)
        self.assertFalse(gate["allowed"])
        big = disk_ok_for_weights(WEIGHT_BYTES_VENDOR + 20 * 1024**3)
        self.assertTrue(big["ok"])

    def test_health(self):
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _RangeHandler)
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            h = health_check(f"http://127.0.0.1:{port}")
            self.assertTrue(h["ok"])
        finally:
            server.shutdown()

    def test_launch_commands(self):
        launches = plan_launch_commands(PINNED_IT_MODEL, PINNED_IT_REVISION, 8000, 8192, 2)
        self.assertIn("vllm", launches["single_gpu"]["shell"])
        self.assertIn(PINNED_IT_REVISION, launches["single_gpu"]["shell"])
        self.assertEqual(launches["multi_gpu"]["tp"], 2)


class TestGemmaEvalWrapper(unittest.TestCase):
    def test_simulate_labeled(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            # Call underlying simulate via wrapper path
            result = run_real_eval.run_simulate("quick60", out, limit=2)
            self.assertIn("模拟", result.get("evidence_label", "") + json.dumps(result, ensure_ascii=False))

    def test_pins_in_wrapper(self):
        self.assertEqual(run_gemma_eval.PINNED_IT_MODEL, PINNED_IT_MODEL)
        self.assertEqual(run_gemma_eval.PINNED_IT_REVISION, PINNED_IT_REVISION)


class TestDecisionArtifacts(unittest.TestCase):
    def test_decision_files_exist(self):
        self.assertTrue((ROOT / "research" / "owner-decision-gemma-4-31b-2026-12-29.md").is_file())
        text = (ROOT / "DECISIONS.md").read_text(encoding="utf-8")
        self.assertIn("D10", text)
        self.assertIn("改", (ROOT / "research" / "owner-decision-gemma-4-31b-2026-12-29.md").read_text(encoding="utf-8"))
        # GPT-OSS assets kept
        self.assertTrue((ROOT / "gpt-oss-120b" / "ROADMAP.md").is_file())
        self.assertTrue((ROOT / "baselines" / "original-capability.md").is_file() or (ROOT / "gemma-4-31b" / "baselines" / "original-capability.md").is_file())


if __name__ == "__main__":
    unittest.main()
