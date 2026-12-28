#!/usr/bin/env bash
# GPT-OSS-120B OpenAI-compatible server launcher sketch (P0-06).
# Default DRY_RUN=1: print plan only. Does not download weights.
# Formal target is 120B. 20B allowed only with ALLOW_20B_SMOKE=1 and never as formal score.
set -euo pipefail

MODEL_ID="${MODEL_ID:-openai/gpt-oss-120b}"
REVISION="${REVISION:-b5c939de8f754692c1647ca79fbf85e8c1e70f8a}"
PORT="${PORT:-8000}"
HOST="${HOST:-127.0.0.1}"
TP="${TP:-1}"
MAX_MODEL_LEN="${MAX_MODEL_LEN:-8192}"
DRY_RUN="${DRY_RUN:-1}"
ALLOW_20B_SMOKE="${ALLOW_20B_SMOKE:-0}"

if [[ "$MODEL_ID" == *"gpt-oss-20b"* && "$ALLOW_20B_SMOKE" != "1" ]]; then
  echo "Refusing gpt-oss-20b without ALLOW_20B_SMOKE=1 (engineering smoke only)." >&2
  exit 2
fi

echo "model=$MODEL_ID revision=$REVISION host=$HOST port=$PORT tp=$TP max_model_len=$MAX_MODEL_LEN dry_run=$DRY_RUN"

CMD=(python -m vllm.entrypoints.openai.api_server
  --model "$MODEL_ID"
  --revision "$REVISION"
  --host "$HOST"
  --port "$PORT"
  --tensor-parallel-size "$TP"
  --max-model-len "$MAX_MODEL_LEN"
)

echo "planned_command: ${CMD[*]}"
echo "notes: Harmony required; prefer vLLM gptoss reasoning/tool parsers; do not overwrite weights."
echo "health: curl -s http://$HOST:$PORT/v1/models"
echo "Prefer: python3 gpt-oss-120b/tools/deploy_gpt_oss_120b.py --machine-label <label>"

if [[ "$DRY_RUN" == "1" ]]; then
  echo "DRY_RUN=1: not starting, not downloading."
  exit 0
fi

echo "DRY_RUN=0 on a GPU host with vLLM installed is required to start." >&2
exec "${CMD[@]}"
