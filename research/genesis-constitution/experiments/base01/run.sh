#!/bin/bash
set -eu
umask 077
: "${GENESIS_CORE:?set to core-selection checkout}"
: "${BASE_PATH:?set to pinned Base snapshot}"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 VLLM_NO_USAGE_STATS=1
src="$(cd "$(dirname "$0")" && pwd)"
export PYTHONPATH="$src/../../cai"
mkdir "$1"
cd "$1"
python "$src/verify.py" >verify.log
python -u "$src/baseline.py"
python "$src/report.py" >report.json
