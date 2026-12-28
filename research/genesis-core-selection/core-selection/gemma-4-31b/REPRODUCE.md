# REPRODUCE — gemma-4-31b

## 决策与元数据

1. 读 `research/owner-decision-gemma-4-31b-2026-12-29.md` 与上级 `DECISIONS.md` D10
2. 读 `evidence/hf-snapshots/google__gemma-4-31B-it.json`

## CPU 工程验证（本机可做）

```bash
cd research/genesis-core-selection/core-selection
python3 -m unittest discover -s tests -v
python3 gemma-4-31b/tools/deploy_gemma_4_31b.py --out gemma-4-31b/evidence/deploy-plan-box.json
```

## 真实部署（需足够磁盘 + GPU 的主机；此处不执行）

```bash
python3 gemma-4-31b/tools/deploy_gemma_4_31b.py --download --weights-dir /data/gemma-4-31B-it
# 在 GPU 主机按 deploy-plan 中的 launch_commands 启动 vLLM
python3 inference/run_gemma_eval.py --suite quick60 --base-url http://127.0.0.1:8000/v1
```
