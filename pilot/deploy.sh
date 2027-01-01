#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
: "${BASE:?}" "${RUN:?}" "${PARSER_SHA256:?review parser first}"
parser="$BASE/scripts/nano_v3_reasoning_parser.py"
echo "$PARSER_SHA256  $parser" | sha256sum -c -
if [[ ! -f "$RUN/merged/ready" ]]; then
  .train/bin/python model.py merge "${TRAIN:?}" "${TEST:?}" "$RUN"
  touch "$RUN/merged/ready"
fi
export VLLM_USE_DEEP_GEMM=0
exec .serve/bin/vllm serve "$RUN/merged" --served-model-name genesis-0.1 \
 --host 127.0.0.1 --port 8000 --dtype bfloat16 --max-model-len 2048 \
 --gpu-memory-utilization 0.9 --mamba-cache-mode align --enforce-eager \
 --reasoning-parser nano_v3 --reasoning-parser-plugin "$parser" \
 --default-chat-template-kwargs '{"enable_thinking":false}'
