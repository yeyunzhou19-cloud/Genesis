#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p runs
python prepare.py
python verify.py --coverage
python baseline.py
for k in ctm hybrid gru weighted;do python study19.py "$k";done
for t in 1 2;do python recurse.py "$t";done
python evaluate.py --pack
python compare.py
python blend.py
python verify.py
python plot.py
