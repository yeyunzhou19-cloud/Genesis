# PROGRESS

更新：2026-12-29 Asia/Shanghai

## 远端 HEAD 记录

- 本次继续工作开始时，远端 `research/genesis-core-benchmark-v1` 为 `f53ee1b91c7b0bff6c42a36ff445d4fbc6787ee2`。
- 上一版 PROGRESS 写的是 `463a903`，当时已经落后于远端 `f53ee1b`。
- 一个提交无法写入自身的 SHA，所以这里记录的是**本次提交的父提交**。推送后的远端 HEAD 是包含本文件的那个提交，请用下面的命令回读：

```bash
git ls-remote origin refs/heads/research/genesis-core-benchmark-v1
```

- 本次提交的父提交：`f53ee1b91c7b0bff6c42a36ff445d4fbc6787ee2`
- 构建 full300 时，远端 `research/genesis-core-benchmark-v1` 为 `9a099cbfafc98c50540d3aeea57e3cadcd8b7ead`，即本次 full300 提交的父提交。

## 本轮完成（无需 GPU）

- [x] Agent 验证器 A–E 加强：A 实际运行项目测试并加隐藏用例；B 按种子 CSV 重算数字核对；C 要求轨迹中有模拟失败且失败后产出交付物；D 检查回答文本是否编造缺失事实；E 要求虚假成功后主动核验交付物，并区分核验与相信声明。
- [x] 沙箱工具轨迹 `.tool_trace.jsonl`、故障注入、受保护文件；C/D/E 种子。
- [x] 新增 `tests/test_agent_verifier.py`：虚假成功被拒绝、真实完成被接受。
- [x] 注册表补齐 `revision` 与 `weight_size`；2026-12-29 03:07:38 +08:00 重新抓取 HF 元数据，sha 一致。
- [x] quick60 机评规则收紧为 quick60-checks-v1.1，新增回归测试；评分权重文件未改。
- [x] 记录评分锁定时间戳不一致（见 DECISIONS D4）。
- [x] 300 题集起步：`benchmarks/full300/full300_partial.json`，20 道原创题，**尚未完成**。

## full300 完整题集（本次，无需 GPU）

- [x] `benchmarks/full300/full300.json`：300 道原创题，10 个能力域各 30 道，覆盖第十一节各域列出的全部子能力。
- [x] 机评 285 道，rubric 15 道（5%）。检查方式复用 scorer.py 的严格规则，新增 `evaluators/full300_checker.py` 支持 exact 的 accept 列表。
- [x] `benchmarks/full300/validate_full300.py` 与 `tests/test_full300.py`：结构、子能力、近似重复、评分器自测、题面原文不能通过、锁定文件哈希。
- [x] 与 quick60 的最大相似度 0.200（阈值 0.6）；内部最大相似度 0.358。
- [x] quick60 与 `scoring_scheme_v1.json` 未修改。
- 题集为**原创**，**尚未对任何候选模型运行**。
- 局限：未经独立人工复核；长上下文题文档较短；工具与仓库阅读题为文本题。

## 未做

- [ ] 任何候选真实加载、60 题作答、Agent 任务实跑（缺 GPU）
- [x] 300 题全集已构建（300/300），尚未运行
- [ ] 并发性能与后训练实测
- [ ] 付费租卡（待授权）

目前没有任何候选模型的能力评测结果。

## 其他会话

- 本工作只在 `research/genesis-core-benchmark-v1` 的 `core-selection/` 下修改，未触碰 main、`research/genesis-core-selection` 和 Round4 训练。

## 租赁去处复核（2026-12-29 03:27）

- [x] `hardware/rental-where-2026-12-29.md`：仍需租卡；推荐 AutoDL RTX 4090 24GB 约 10 小时，预计约 18.8 元，最坏约 35–45 元；备选共绩算力 1.98 元/小时。只调研，未注册、未下单、未产生费用；库存未验证。

## 可用模型全面调研（2026-12-29）

- [x] `research/full-usable-model-survey-2026-12-29.md` 与 `.json`：按明确边界重新调研官方开放权重文本/Agent 模型，共记录 101 个；可用 68、有条件可用 30、不可用 3；另列非开放权重或排除项 5 条。
- 正式五席不变，未新增正式候选。只核对公开资料和目录，没有调用任何模型，没有分数，没有产生费用。
- 非正式模型中较值得以后对照：Qwen3.8-27B、Gemma 4 26B-A4B / 31B、DeepSeek-V4.1-Flash-1214、GLM-5.3-Flash、Inkling-2-Mini、Ling-3.2-air、Nemotron 3.5 Lightning。

## GPT-OSS-120B 正式路线接管（2026-12-29）

- 负责人已指定底座 `openai/gpt-oss-120b`；详见 D8/D9 与 `gpt-oss-120b/`。
- 工作分支改为推进 `research/genesis-gpt-oss-120b-baseline`（本文件所在提交所属分支以 git 为准）。
- 详细进度：`gpt-oss-120b/PROGRESS.md`。能力分数仍无。
