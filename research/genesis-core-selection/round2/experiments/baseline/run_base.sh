#!/bin/bash
B=/workspace/genesis/research/genesis-core-selection/round2
PY=/workspace/core-sel-work/venv/bin/python
cd /workspace/core-sel-work/round2
$PY $B/evaluation/evaluate2.py --model /workspace/core-sel-work/models/SmolLM2-135M-Instruct --label r2-base-test --inputs $B/datasets/test.inputs.jsonl --out baseline/r2-base-test --max-new-tokens 256 --threads 4 > baseline/test.log 2>&1
$PY $B/evaluation/evaluate2.py --model /workspace/core-sel-work/models/SmolLM2-135M-Instruct --label r2-base-validation --inputs $B/datasets/validation.inputs.jsonl --out baseline/r2-base-validation --max-new-tokens 256 --threads 4 > baseline/val.log 2>&1
