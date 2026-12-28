# HANDOFF — gpt-oss-120b baseline

1. 工作树：`/workspace/genesis-gpt-oss-120b-baseline`，分支 `research/genesis-gpt-oss-120b-baseline`。
2. **不要**切换/stash/reset：`/workspace/genesis`、`genesis-core-benchmark-v1`、`genesis-data-engine`。
3. 正式底座：`openai/gpt-oss-120b` @ `b5c939de8f754692c1647ca79fbf85e8c1e70f8a`。
4. 先跑：`cd research/genesis-core-selection/core-selection && python3 -m unittest discover -s tests -v`。
5. 部署计划：`python3 gpt-oss-120b/tools/deploy_gpt_oss_120b.py --machine-label <名> --out gpt-oss-120b/evidence/deploy-plan.json`。
   - 校验本地权重：`--verify-only --weights-dir ...`
   - 健康检查：`--health-url http://127.0.0.1:8000`
   - `--download` 仅在磁盘门禁通过时才会拉权重；默认不拉；本 helper **不**启动 vLLM。
6. 真评测：有端点后 `python3 inference/run_real_eval.py --suite quick60 --reasoning-effort medium --out-dir ...`；失败非 0；续跑默认开启；模拟必须加 `--simulate`。
7. 评分走现有 `scorer.py` / `full300_checker.py`；锁定文件勿改；改权重升 v2。
8. 网吧机若在跑 Round4，只读查看，不杀进程、不占 GPU。
9. 复用调研见 `REUSE_SURVEY.json`；Axolotl/LLaMA-Factory/verl/OpenRLHF 已补文件与符号；无运行时兼容结论。

## 2026-12-29 更新（D10）

负责人将正式底座切换为 Gemma 4 31B。本目录与分支 `research/genesis-gpt-oss-120b-baseline` **完整保留**作对照与工程资产，不删除。新工作见 `../gemma-4-31b/` 与分支 `research/genesis-gemma-4-31b`。
