# Genesis Core 选型工程（core-selection）

分支：`research/genesis-core-benchmark-v1`  
基线：`research/genesis-core-selection` @ `be8fdbd243c5708d6b9f0949712ee501798054da`  
日期：2026-12-29（Asia/Shanghai）

本目录服务 **Genesis Core** 路线（核心基础模型选型），与 Round4 知识蒸馏（Research）并行且隔离。

## 结论摘要（阶段0/1，无 GPU 实测）

- **正式候选**：A Gemma4-12B、B Cascade-3 30B-A3B、C gpt-oss-120b、D Qwen4-35B-A3B、E Gemma4-E2B-it。
- **许可门禁**：五者当前证据下均具备准入资格（详见 license-matrix）。
- **暂定优先实测**：`google/gemma-4-12B-it`（审计理由：主规格中权重最小、Apache、工程成熟；**非**能力实测排名）。
- **租卡建议**：4090 24GB × ~10h，预计约 20 元，最坏预留 50 元内（共绩/AutoDL 价源见 rental-plan；**未消费**）。
- SmolLM2 不是 Core 候选。

## 目录

见各子目录 README / 文件；入口文档：PROGRESS.md、HANDOFF.md、DECISIONS.md、REPRODUCE.md。

## full300

`benchmarks/full300/full300.json`：300 道原创完整评测题，10 域各 30 道，285 道可机评。尚未对任何候选模型运行。说明见 `benchmarks/full300/README.md`。
