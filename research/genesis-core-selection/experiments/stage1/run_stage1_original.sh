#!/bin/bash
set -u
cd /workspace/core-sel-work && . venv/bin/activate
B=/workspace/genesis/research/genesis-core-selection
D=$B/datasets/teacher_qwen3_0.6b/train.teacher.jsonl
T=$B/datasets/test.inputs.jsonl
V=$B/datasets/validation.inputs.jsonl
for seed in 42 43; do
  python $B/training/train_sft.py --model models/SmolLM2-135M-Instruct --condition teacher_verified --data $D --out runs/s1-teacher-s$seed --seed $seed --epochs 2 > runs/s1-teacher-s$seed.log 2>&1
  python $B/training/train_sft.py --model models/SmolLM2-135M-Instruct --condition reference --match-verified --data $D --out runs/s1-reference-s$seed --seed $seed --epochs 2 > runs/s1-reference-s$seed.log 2>&1
done
for seed in 42 43; do
  for c in teacher reference; do
    python $B/evaluation/evaluate.py --model runs/s1-$c-s$seed/final --label s1-$c-s$seed --inputs $T --out evals/s1-$c-s$seed-test > evals/s1-$c-s$seed-test.log 2>&1
    python $B/evaluation/evaluate.py --model runs/s1-$c-s$seed/final --label s1-$c-s$seed --inputs $V --out evals/s1-$c-s$seed-val > evals/s1-$c-s$seed-val.log 2>&1
  done
done
echo ALLDONE
