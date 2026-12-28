# 决策记录（DECISIONS）

## D0 — 2026-12-29：分支与范围

- 基于 `origin/research/genesis-core-selection` @ `be8fdbd` 建 `research/genesis-core-benchmark-v1`。
- 仅新增 `research/genesis-core-selection/core-selection/`。
- 不碰 Round4 训练、不改 main、不争抢本机 GPU。

## D1 — 正式候选五席

- A/B/C 为任务书三候选（当日 HF 核验通过）。
- 新增 D `Qwen/Qwen4-35B-A3B`：中文生态 + Apache + MoE 成本对照。
- 新增 E `google/gemma-4-E2B-it`：低成本 Lite/备用对照。
- DeepSeek/GLM Flash 因体积过大不进本轮正式席。

## D2 — 评分锁定

- 锁定 `evaluators/scoring_scheme_v1.json` **早于**任何候选能力实测。

## D3 — 首测优先级（暂定，基于审计非实测）

- **优先租卡实测：A Gemma 4 12B-it**（体积最小的主规格、Apache、框架成熟、可顺带验证 E）。

## D4 — 锁定时间戳不一致（记录，不改权重）

- `evaluators/scoring_scheme_v1.json` 的 `locked_at` 与 `evaluators/SCORING_LOCK.md` 写的是 2026-12-29 03:30（Asia/Shanghai）。
- `benchmarks/quick60/quick60.json` 的 `created_at` 写的是 2026-12-29T03:40:00+08:00。
- 但包含这些文件的提交时间是：`0906578` 2026-12-29 03:06:00 +0800，`463a903` 03:06:08 +0800，`f53ee1b` 03:06:12 +0800；文件修改时间约为 03:04–03:05 +0800。
- 结论：声明的锁定时间晚于实际提交时间约 24–34 分钟，属于时间戳填写错误。锁定内容本身没有因此改变。
- 处理：不修改 `locked_at`、`created_at`，也不修改任何权重。以 git 提交时间作为这些文件已存在的证据。此后任何评分变更仍须升版本并在此记录。
- `scoring_scheme_v1.json` 的 SHA-256 为 `04b53fc57aa2e3af2da4873f25b1824ebe0bbcfc7dca03b1599997ab9b3921d7`，由 `tests/test_quick60_checks.py` 校验未被改动。

## D5 — quick60 机评规则收紧（quick60-checks-v1.1）

- 只修改题目的检查方式，题目文本、数量和每域 6 题的分布不变；评分权重不变。
- 原因：部分 `contains_any` / `starts_with_any` / 只数编号行 / 只查 JSON 键的规则会让错误答案通过。例如 Q01 的期望词包含“方案”，而原句本身就有“方案”。
- 变更逐题记录在各题的 `check_note`。11 道 rubric 题仍需人工评审。
- 此时没有任何候选模型作答，因此不存在看到结果后改规则的情况。

## D6 — Agent 验证器加强

- 任务成功只依据沙箱产物、独立执行的测试和工具层轨迹。模型声明和调用方布尔值不作为通过依据。
- 轨迹与故障注入文件对模型侧工具设为不可读写。

## D7 — full300 题集构建

- 新建 `full300.json`，不改写早期 `full300_partial.json`，不改 quick60，不改锁定评分权重。
- id 使用 `FB-<area>-NNN`，避免与起步题 `F001`–`F020` 和 quick60 的 `Qxx` 冲突。
- 近似重复判定：归一化后字符三元组 Jaccard ≥ 0.6 视为近似重复。
- exact 题增加可选 `accept`，仍为整段精确匹配，不引入关键词包含判断。

## D8 — 负责人指定 Genesis Core 使用 GPT-OSS-120B

- 2026-12-29，负责人说：“决定了直接用gptoss”，随后补充：“120b”。
- 指定模型为 `openai/gpt-oss-120b`（正式候选 C），不是 `openai/gpt-oss-20b`。
- 这是负责人决定，不是能力评测排名。没有任何候选完成能力评测。
- 详见 `research/owner-decision-gpt-oss-120b-2026-12-29.md`。
- 未下载权重，未部署，未开始后训练。未改 main。

## D9 — 正式接管 GPT-OSS-120B 自主研发路线（2026-12-29）

- 负责人正式确定 `openai/gpt-oss-120b` 为 Genesis **第一代模型底座**。
- **暂停**其他基础模型选型，停止扩大正式候选名单。正式五席登记保留作历史与潜在教师/对照，不再作为选型竞争。
- **保留**此前全部研究成果、实验代码、训练数据、评测体系与历史记录；不删除任何已有资产。
- 当前研发路线：
  1. GPT-OSS-120B 原始模型
  2. 本地自主部署
  3. 原始能力基准测试
  4. 自主数据工程
  5. 针对性后训练
  6. 知识与能力蒸馏
  7. 强化学习
  8. Genesis Core 1.0
- **暂缓且保留、不作为当前交付前置条件**：从零基础预训练、自创基础架构、CTM 融合、参数规模扩展、RSI、其他基础模型选型。
- 工作分支：`research/genesis-gpt-oss-120b-baseline`。不改 main。不争抢 Round4 GPU。
- 决策文件来源：从 `cdf919c` 复制 `research/owner-decision-gpt-oss-120b-2026-12-29.md`，未 force-push、未改写历史。


## D10 — 负责人将正式底座从 GPT-OSS-120B 切换为 Gemma 4 31B（2026-12-29）

- 此前 D8/D9 指定 `openai/gpt-oss-120b` 为第一代底座。
- 负责人列出六步（部署 31B IT → 原始评测 → 引入 31B Base → 后训练与蒸馏 → 强化学习 → Genesis 1.0），并回复「改」。
- **新正式路线**：`google/gemma-4-31B-it` 先部署与原始能力评测；随后引入 `google/gemma-4-31B` Base 做自主后训练。
- **GPT-OSS-120B**：暂停作为正式底座，**完整保留**评测工程、文档、分支与历史，作对照与可复用资产；不删除。
- 工作分支：`research/genesis-gemma-4-31b`（从 `49999d4` 新建）。不改 main，不改写 GPT-OSS baseline 分支。
- 详见 `research/owner-decision-gemma-4-31b-2026-12-29.md`。
- 未下载权重，未部署，未实测能力分。
