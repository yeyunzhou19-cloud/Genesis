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

## full300

- 题集：`benchmarks/full300/full300.json`（300 道，原创，尚未对任何候选模型运行）。
- 源文件：`benchmarks/full300/sources/`（目录名避开了 .gitignore 中的 `build/`）。
- 评分：`evaluators/full300_checker.py` 的 `score_full300(answers)`。rubric 题需人工评审。
- 校验：`python3 benchmarks/full300/validate_full300.py`。
- 下一步：人工抽查题目与答案；获得算力后先跑 quick60，再对剩余候选跑 full300。

## GPT-OSS-120B 路线

- 交接以 `gpt-oss-120b/HANDOFF.md` 为准。
- 底座已定，停止扩大选型；保留历史资产。
