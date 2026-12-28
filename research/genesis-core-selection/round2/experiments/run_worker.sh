#!/bin/bash
# Round-2 grid worker: trains and evaluates a list of "GROUP SEED" jobs sequentially.
# Usage: run_worker.sh <budget_mode> <token_budget> <epochs> <jobs...>
set -u
MODE=$1; BUDGET=$2; EPOCHS=$3; shift 3
W=/workspace/core-sel-work
B=/workspace/genesis/research/genesis-core-selection/round2
PY=$W/venv/bin/python
TAG=tok
[ "$MODE" = "epochs" ] && TAG=ep2
for job in "$@"; do
  G=${job%:*}; S=${job#*:}
  OUT=$W/round2/runs/r2-$TAG-$G-s$S
  mkdir -p $OUT
  if [ ! -f $OUT/train_log.json ]; then
    $PY $B/training/train_group.py --model $W/models/SmolLM2-135M-Instruct --group $G \
      --data $B/datasets/groups/group_$G.jsonl --out $OUT --seed $S --budget-mode $MODE \
      --token-budget $BUDGET --epochs $EPOCHS --threads 4 > $OUT/train_stdout.log 2>&1 || { echo "TRAIN FAIL $G $S"; continue; }
  fi
  for split in test validation; do
    if [ ! -f $W/round2/evals/r2-$TAG-$G-s$S-$split.summary.json ]; then
      $PY $B/evaluation/evaluate2.py --model $OUT/final --label r2-$TAG-$G-s$S-$split \
        --inputs $B/datasets/$split.inputs.jsonl --out $W/round2/evals/r2-$TAG-$G-s$S-$split \
        --max-new-tokens 256 --threads 4 > $W/round2/evals/r2-$TAG-$G-s$S-$split.log 2>&1 || echo "EVAL FAIL $G $S $split"
    fi
  done
  echo "DONE $TAG $G $S $(date +%H:%M:%S)"
done
