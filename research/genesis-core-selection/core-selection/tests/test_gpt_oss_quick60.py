"""Local simulated transport only. No model scores."""
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "inference"))
import gpt_oss_quick60 as runner


class Stub(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, obj):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(obj).encode())

    def do_GET(self):
        self.reply({"data": [{"id": self.server.model}]})

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.requests.append(req)
        self.reply({"model": self.server.model, "choices": [{
            "finish_reason": "length" if len(self.server.requests) == 3 else "stop",
            "message": {"content": "stub", "reasoning": "excluded"}}]})


class Baseline(unittest.TestCase):
    def test_simulation(self):
        with HTTPServer(("127.0.0.1", 0), Stub) as server, tempfile.TemporaryDirectory() as d:
            port, out = server.server_port, Path(d)
            server.requests = []
            server.model = "wrong"
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with self.assertRaisesRegex(ValueError, "alias"):
                    runner.run(port, out)
                server.model = runner.ALIAS
                with self.assertRaisesRegex(ValueError, "length"):
                    runner.run(port, out)
                self.assertFalse((out / "summary.json").exists())
                runner.run(port, out)
                runner.run(port, out)
                self.assertEqual(len(server.requests), 61)
                for req in server.requests:
                    self.assertEqual(set(req["messages"][0]), {"role", "content"})
                    self.assertEqual(req["model"], runner.ALIAS)
                self.assertNotIn("excluded", (out / "Q01.json").read_text())
                summary = json.loads((out / "summary.json").read_text(encoding="utf8"))
                self.assertEqual(summary["answered"], 60)
                self.assertEqual(summary["checked"], 47)
                self.assertEqual(len(summary["pending"]), 13)
                self.assertIsNone(summary["composite_score"])
            finally:
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    unittest.main()
