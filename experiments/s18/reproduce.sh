#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p runs
python prepare.py
python coverage.py
python study18.py
python control12.py
python replicate.py
python count18.py
python evaluate18.py --pack
python replica_eval.py --pack
python diagnostics18.py
python errors18.py
python results18.py
python plot18.py
python verify18.py
