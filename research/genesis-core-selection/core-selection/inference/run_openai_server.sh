#!/usr/bin/env bash
# 部署草图：启动 OpenAI 兼容推理服务（需 GPU 主机）。默认 dry-run。
set -euo pipefail
MODEL_ID="${MODEL_ID:-google/gemma-4-12B-it}"
REVISION="${REVISION:-43c9d014b231474fa7212dbb48a762566c2b255d}"
PORT="${PORT:-8000}"
DRY_RUN="${DRY_RUN:-1}"

echo "model=$MODEL_ID revision=$REVISION port=$PORT dry_run=$DRY_RUN"
if [[ "$DRY_RUN" == "1" ]]; then
  echo "DRY_RUN=1：不启动服务、不下载权重。在 GPU 主机上设置 DRY_RUN=0 并安装 vLLM 后重试。"
  exit 0
fi

# 示例（未在本 box 执行）：
# python -m vllm.entrypoints.openai.api_server --model "$MODEL_ID" --revision "$REVISION" --port "$PORT"
echo "请按候选官方推荐参数补齐 TP/量化等标志；保留官方 tokenizer 与工具解析器。"
