# 300 题完整评测集（full300-v1）

- 文件：`full300.json`，共 **300** 道题，10 个能力域，每域 **30** 道。
- 性质：**原创**。全部题目由 Genesis Core 选型工程编写，未复制受版权或许可证限制的公开评测题原文。
- 状态：**尚未对任何候选模型运行**。没有任何候选模型的 full300 分数。
- 证据标签：题集构建与 CPU 校验为**已实际执行**；模型作答为**尚未验证**。
- `full300_partial.json` 是早期 20 道起步题，保留作历史记录，不计入这 300 道。
- 与 `benchmarks/quick60/quick60.json` 相互独立；quick60 及其检查规则未改动。

## 能力域与子能力

每域覆盖任务书第十一节列出的全部子能力，子能力写在每题的 `subskill` 字段。

| 能力域 | 题数 | 机评 |
| --- | --- | --- |
| 中文理解与表达 chinese | 30 | 25 |
| 逻辑推理 reasoning | 30 | 30 |
| 自主决策 decision | 30 | 28 |
| 长期任务规划 planning | 30 | 24 |
| 工具调用 tools | 30 | 30 |
| 编程能力 coding | 30 | 30 |
| 工作执行能力 execution | 30 | 28 |
| 长上下文与记忆适配 longctx | 30 | 30 |
| 自我纠错 selfcorr | 30 | 30 |
| 可靠性 reliability | 30 | 30 |

机评题 285 道，rubric 题 15 道（`machine_checkable: false`，需人工评审）。rubric 题集中在开放写作、计划撰写和不确定性表达。

检查类型：exact 150、choice 82、yesno 27、code_tests 16、json_fields 10、rubric 15。
难度：easy 4、medium 166、hard 130。

## 字段

`id`（形如 `FB-<area>-NNN`）、`area`、`area_name`、`subskill`、`difficulty`、`prompt`、`check_type`、`expected` 或 `rubric`、`machine_checkable`、`originality`。
exact 题可带 `accept`（其他同样正确的整段答案）；部分题带 `require_all`、`reject_regex`、`max_chars` 约束。

## 评分

`evaluators/full300_checker.py` 复用 `evaluators/scorer.py` 的检查方式，只额外支持 exact 的 `accept` 列表。`scorer.py` 与锁定的 `evaluators/scoring_scheme_v1.json` 未修改。

## 复现

```bash
cd research/genesis-core-selection/core-selection
python3 benchmarks/full300/sources/build_full300.py      # 由 sources/a_*.py 重新生成 full300.json 与 full300_selftest.json
python3 benchmarks/full300/validate_full300.py           # 校验，退出码 0 为通过
python3 -m unittest discover -s tests -v                 # 含 tests/test_full300.py
```

校验内容：题数 ≥ 300、10 域覆盖且均衡、子能力覆盖、id 唯一、必填字段、rubric 为少数、与 quick60 及内部的近似重复（字符三元组 Jaccard，阈值 0.6）、每道机评题用正确答案和错误答案自测、题面原文和空回答不能通过、quick60 与评分权重文件的 SHA-256 未变。

校验结果：`evidence/full300-validation.json`。

## 已知局限

- 题目未经独立人工复核；答案正确性由编写时核对和评分器自测支持。
- 长上下文题的“文档”只有数百字，只能测信息定位和约束保持，不能代表 8K 以上真实长上下文。
- 工具调用、编程中的仓库阅读题是文本题，不等于第十四节的真实隔离工具执行。
- exact 题要求整段匹配，格式不同但语义正确的回答会被判错；`accept` 只覆盖了少量写法。
- 难度以 easy 为主的题很少，整体偏中难。
