# HANDOFF

## 给下一任执行者

1. 工作目录：`/workspace/genesis-core-benchmark-v1`（或新 worktree 同一分支）。
2. **不要**操作 `/workspace/genesis` 原 checkout 的分支切换/stash。
3. 只改 `research/genesis-core-selection/core-selection/`。
4. 租卡前必须负责人明确批准金额与平台。
5. 先跑：`python3 tests/test_core_selection_cpu.py`。
6. 有 GPU 后：按 `hardware/rental-plan.md` 先测 A（+E），再考虑 B/C/D。
7. 评分方案已锁定；改权重需升 v2。

## 关键路径

- 注册表：`registry/candidate-registry.json`
- 复用：`research/reuse-manifest.json`
- 题集：`benchmarks/quick60/quick60.json`
