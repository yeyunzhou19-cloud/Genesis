# GPT-OSS-120B 路线可复用资产清单（P0-01）

更新：2026-12-29 Asia/Shanghai  
工作树：`/workspace/genesis-gpt-oss-120b-baseline` @ 将随提交更新  
原则：**禁止重复建设已有且可复用的功能**；本清单只登记，不删除任何资产。

## 1. 核心选型与评测（本仓库 `core-selection/`）

| 资产 | 路径 | 状态 | 复用方式 |
| --- | --- | --- | --- |
| 决策记录 | `DECISIONS.md` D0–D9 | 有效 | 继续追加，不改锁定评分 |
| 交接/进度/复现 | `HANDOFF.md` `PROGRESS.md` `REPRODUCE.md` `README.md` | 有效 | 本路线文档见 `gpt-oss-120b/` |
| 候选 C 配置 | `configs/candidates/C.json` | 有效 | 正式底座；revision 已钉死 |
| 适配层 | `adapters/genesis_adapter.py` | 有效 | OpenAI 兼容客户端封装 |
| Quick60 本地 runner | `inference/gpt_oss_quick60.py` | 可用（模拟+真实端点） | 真实基线前必须先跑 |
| OpenAI server 草图 | `inference/run_openai_server.sh` | 草图 | 由 `gpt-oss-120b/tools/deploy_gpt_oss_120b.py` 接管完善 |
| Hosted Full300 | `inference/run_hosted_full300.py` | 接口存在 | 完善为本地/远程真实评测接口；模拟须标注 |
| Scorer | `evaluators/scorer.py` | 锁定配套 | 不改权重 |
| Full300 checker | `evaluators/full300_checker.py` | 有效 | 真跑 Full300 时用 |
| 评分方案 v1 | `evaluators/scoring_scheme_v1.json` | **已锁定** | 改权重必须升 v2 |
| Quick60 题集 | `benchmarks/quick60/quick60.json` | 未对 120B 实跑 | 评测用；**禁止作训练数据** |
| Full300 题集 | `benchmarks/full300/full300.json` | 未对任何模型实跑 | 同上 |
| Agent 沙箱 | `agent-sandbox/` | 有效 | 模型生成代码不得在宿主机直接执行 |
| CPU 测试 | `tests/test_*.py` | 应常绿 | P0-04 必跑 |
| 候选注册表 | `registry/candidate-registry.json` | 有效 | C 为底座；A/B/D/E 作教师/对照 |
| 旧复用审计 | `research/reuse-manifest.json` `reuse-audit.md` | 部分过时 | 被 `gpt-oss-120b/REUSE_SURVEY.*` 扩展，不删除 |

## 2. 小模型蒸馏/教师实验（工程对照，非核心成绩）

| 资产 | 路径 | 必须保留的结论 |
| --- | --- | --- |
| Stage1 结果 | `research/genesis-core-selection/reports/stage1_results.md` | **不得默认教师答案优于标准答案**。修正后对照：测试集学教师约 44.87%、学标准答案约 43.85%（两种子平均）；验证集教师条件更高，差距主要来自 `math_word_add`。无效对照 s1-reference-s42/s43 已标记保留。 |
| 实验状态 | `.../reports/experiment_status.md` | 小模型工程可行性已验证；候选核心无统一基线 |
| Round4 | `research/genesis-core-selection/round4/` | 用户机上仍可能在跑评测；**不得终止** |
| 训练脚本 | `research/genesis-core-selection/` 下 training/evaluation（若存在） | 可作流水线模板，不可把分数当 120B 成绩 |

## 3. 数据工程分支（只读对照，不改该 worktree）

| 资产 | 位置 | 说明 |
| --- | --- | --- |
| `research/genesis-data-engine` | `/workspace/genesis-data-engine` @ `b92964c` | 独立 worktree；本路线需要时只复制可复用模块，不切换其分支 |

## 4. 其他 worktree（只读，禁止改动）

- `/workspace/genesis` → `research/genesis-core-selection` @ `33c2402`
- `/workspace/genesis-core-benchmark-v1` → `research/genesis-core-benchmark-v1` @ `cdf919c`（含 D8 原文）
- 本树：`/workspace/genesis-gpt-oss-120b-baseline` → `research/genesis-gpt-oss-120b-baseline`

## 5. 明确不重建

- 不重写 scorer / scoring_scheme_v1 / quick60 / full300 题面。
- 不重做五席候选 HF 抓取（已有 evidence/hf-snapshots）。
- 不重做 Stage1/Round4；只引用其结论。
- 不另起一套 Agent 沙箱。

## 6. 证据标签约定（沿用）

`已实际执行` / `模拟验证` / `静态代码审计` / `厂商公开数据` / `理论估算` / `尚未验证`
