# EXPERIMENT_REGISTRY

| ID | 类型 | 模型 | 状态 | 分数 | 证据 |
| --- | --- | --- | --- | --- | --- |
| BASE-120B-QUICK60 | 原始基线 | gpt-oss-120b@b5c939de | 尚未运行 | 无 | — |
| BASE-120B-FULL300 | 原始基线 | gpt-oss-120b@b5c939de | 尚未运行 | 无 | — |
| TOOL-CPU-2026-12-29 | 工程 | n/a | 本轮 | 见 tests | evidence/ |
| STAGE1-SMOL-TEACHER | 工程对照 | SmolLM2-135M | 历史完成 | 见 stage1_results.md | 不可作 120B 成绩 |
| ROUND4-PILOT-E | 蒸馏评测 | SmolLM2 系 | 用户机可能仍在跑 | 不在此登记为 Core 成绩 | 4008 只读可见 evaluate_sft.py |

规则：无真实 120B 输出不得填写能力分数；模拟行必须标明 `模拟验证`。
