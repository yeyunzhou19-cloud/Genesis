#!/usr/bin/env bash
set -eu
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
for model in ctm lstm; do
    python run.py "$model" 42 smoke > "smoke_$model.log"
    for seed in 42 43 44; do
        python run.py "$model" "$seed" small > "small_${model}_$seed.log"
    done
done
python verify.py
