# HANDOFF — gemma-4-31b

- 正式路线：Gemma 4 31B IT → 原始评测 → Base → 后训练/蒸馏 → RL → Genesis 1.0
- GPT-OSS-120B 工程完整保留，不作正式底座
- 部署：`python3 gemma-4-31b/tools/deploy_gemma_4_31b.py`（默认 dry-run）
- 评测：`python3 inference/run_gemma_eval.py --suite quick60 --base-url http://127.0.0.1:8000/v1`（需本地端点）；`--simulate` 仅标模拟验证
- 钉死 IT revision：`842da3794eaa0b77d5f08bae87a17459d91ff475`
- 钉死 Base revision：`5bbc2fb1c1b2c611d06e3d9f23c170ba21659d89`
- 不改 main；不争抢 Round4；本机不下载权重
