# HANDOFF — gpt-oss-120b baseline

1. 工作树：`/workspace/genesis-gpt-oss-120b-baseline`，分支 `research/genesis-gpt-oss-120b-baseline`。
2. **不要**切换/stash/reset：`/workspace/genesis`、`genesis-core-benchmark-v1`、`genesis-data-engine`。
3. 正式底座：`openai/gpt-oss-120b` @ `b5c939de8f754692c1647ca79fbf85e8c1e70f8a`。
4. 先跑：`cd research/genesis-core-selection/core-selection && python3 -m unittest discover -s tests -v`。
5. 部署计划：`python3 gpt-oss-120b/tools/deploy_gpt_oss_120b.py --machine-label <名> --out gpt-oss-120b/evidence/deploy-plan.json`。
6. 真评测：有端点后 `python3 inference/run_real_eval.py --suite quick60 --out-dir ...`；模拟必须加 `--simulate`。
7. 评分锁定文件勿改；改权重升 v2。
8. 网吧机 4008 若在跑 Round4，只读查看，不杀进程、不占 GPU。
