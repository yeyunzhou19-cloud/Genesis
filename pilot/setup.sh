#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 -m venv .train
.train/bin/pip install 'transformers>=5' peft accelerate torch
.train/bin/pip freeze > .train/versions.txt
python3 -m venv .serve
.serve/bin/pip install 'vllm>=0.25.1'
.serve/bin/pip freeze > .serve/versions.txt
.train/bin/hf download nvidia/Nemotron-Labs-Cascade-3-30B-A3B --revision "${REV:?full reviewed HF revision}" --local-dir "${BASE:?empty base path}"
