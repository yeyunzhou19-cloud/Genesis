"""Genesis C first: original GPT-OSS-120B, no training, no paid API.

From core-selection/ on a vLLM GPU host, run in two terminals:
  python3 inference/gpt_oss_quick60.py serve
  python3 inference/gpt_oss_quick60.py run --out /tmp/genesis-c-01

Repeat run to resume interrupted requests. Use a fresh output directory
for each independent trial. No arguments = offline preflight only.
The serving alias identifies the requested revision, not a weight attestation.
"""
import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evaluators"))
from scorer import QUICK60, check_answer

CONFIG = json.loads((ROOT / "configs/candidates/C.json").read_text(encoding="utf8"))
MODEL = CONFIG["model_id"]
REV = CONFIG["revision"]
ALIAS = MODEL + "@" + REV
QUESTIONS = QUICK60["questions"]
HOST = "127.0.0.1"


def request_for(q):
    return dict(CONFIG["default_sampling"], model=ALIAS, reasoning_effort="medium",
                messages=[{"role": "user", "content": q["prompt"]}])


def api(port, path, body=None):
    conn = http.client.HTTPConnection(HOST, port, timeout=300)
    try:
        conn.request("GET" if body is None else "POST", "/v1/" + path,
                     None if body is None else json.dumps(body),
                     {"Content-Type": "application/json"})
        res = conn.getresponse()
        if res.status != 200:
            raise RuntimeError(f"{path}: HTTP {res.status}")
        return json.loads(res.read())
    finally:
        conn.close()


def extract(response):
    if response["model"] != ALIAS:
        raise ValueError("Wrong model returned")
    choice = response["choices"][0]
    msg = choice["message"]
    answer = msg.get("content")
    if (choice["finish_reason"] != "stop" or msg.get("tool_calls")
            or not isinstance(answer, str) or not answer.strip()):
        raise ValueError("Incomplete final answer: " + str(choice.get("finish_reason")))
    return answer


def save(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
    temp.replace(path)


def run(port, out):
    if ALIAS not in [m["id"] for m in api(port, "models")["data"]]:
        raise ValueError("Pinned GPT-OSS alias missing. Start with serve.")
    out.mkdir(parents=True, exist_ok=True)
    fingerprint = hashlib.sha256(json.dumps(
        [CONFIG, QUICK60, request_for(QUESTIONS[0])], sort_keys=True
    ).encode() + (ROOT / "evaluators/scorer.py").read_bytes()).hexdigest()
    rows = []
    for q in QUESTIONS:
        path = out / (q["id"] + ".json")
        if path.exists():
            row = json.loads(path.read_text(encoding="utf8"))
            if row["fingerprint"] != fingerprint or row["id"] != q["id"]:
                raise ValueError("Incompatible checkpoint: " + str(path))
        else:
            print(q["id"], flush=True)
            start = time.monotonic()
            response = api(port, "chat/completions", request_for(q))
            row = dict(id=q["id"], fingerprint=fingerprint, model=ALIAS,
                       answer=extract(response), seconds=time.monotonic()-start,
                       usage=response.get("usage"))
            save(path, row)
        rows.append(row)
    # Do not execute generated Python on the inference host.
    checks = {}
    pending = {}
    for q, row in zip(QUESTIONS, rows):
        if q["check_type"] in ("code_tests", "rubric") or not q["machine_checkable"]:
            pending[q["id"]] = q["check_type"]
        else:
            checks[q["id"]] = check_answer(q, row["answer"])
    summary = dict(model=ALIAS, sampling=CONFIG["default_sampling"], effort="medium",
                   fingerprint=fingerprint, answered=len(rows), checked=len(checks),
                   passed=sum(bool(c["passed"]) for c in checks.values()),
                   pending=pending, composite_score=None)
    save(out / "summary.json", dict(summary, checks=checks))
    print(json.dumps(summary))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", nargs="?", default="plan", choices=["plan", "serve", "run"])
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if MODEL != "openai/gpt-oss-120b" or CONFIG["protocol"] != "harmony" or len(REV) != 40:
        parser.error("Check candidate C")
    if len(QUESTIONS) != 60 or len({q["id"] for q in QUESTIONS}) != 60:
        parser.error("Expected 60 unique questions")
    for q in QUESTIONS:
        request_for(q)
    cmd = ["vllm", "serve", MODEL, "--revision", REV, "--tokenizer-revision", REV,
           "--served-model-name", ALIAS, "--host", HOST, "--port", str(args.port),
           "--max-model-len", "8192", "--max-num-seqs", "1"]
    if args.mode == "plan":
        print("Offline preflight: 60 requests prepared, zero sent.\n" + " ".join(cmd))
    elif args.mode == "serve":
        os.execvp(cmd[0], cmd)
    else:
        if not args.out:
            parser.error("run requires --out")
        run(args.port, args.out)


if __name__ == "__main__":
    main()
