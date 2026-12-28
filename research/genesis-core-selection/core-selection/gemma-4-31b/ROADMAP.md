# ROADMAP — Genesis Core on Gemma 4 31B

更新：2026-12-29 Asia/Shanghai

## 正式路线（负责人「改」）

1. 部署 Gemma 4 31B IT（`google/gemma-4-31B-it`）
2. 完成原始能力评测（Quick60 → Full300；补充公开评测按许可选做）
3. 引入 Gemma 4 31B Base（`google/gemma-4-31B`）
4. 开展自主后训练与蒸馏
5. 开展强化学习
6. 发布 Genesis 1.0

## 与 GPT-OSS 的关系

- `openai/gpt-oss-120b` 暂停作正式底座，**完整保留** `gpt-oss-120b/` 工程与分支 `research/genesis-gpt-oss-120b-baseline`。
- 评分器、题集、沙箱、硬件检测等继续复用，不重建。

## 暂缓（保留，非前置）

从零预训练 / 自创架构 / CTM / 扩参 / RSI / 其他底座选型竞争

## 当前阶段（无 GPU 也可推进）

| ID | 内容 | 状态 |
| --- | --- | --- |
| G0-01 | 登记底座切换决策 | 本轮 |
| G0-02 | HF 元数据核验（不下载权重） | 本轮 |
| G0-03 | Gemma 部署工具（dry-run / 断点续传 / 校验） | 本轮 |
| G0-04 | Quick60/Full300 评测接口对接 | 本轮 |
| G0-05 | 硬件需求文档（推理 vs 训练分开） | 本轮 |
| G0-06 | CPU 测试 | 本轮 |
| G1 | 合适机器下载 IT 权重并拉起推理 | 阻塞：缺 GPU/磁盘 |
| G2 | 真实 Quick60 / Full300 基线 | 阻塞：依赖 G1 |
| G3 | 引入 Base 与后训练 | 依赖 G2 |

## 硬约束

不改 main；不删 GPT-OSS 历史；不争抢 Round4 GPU；不租卡/付费 API 除非负责人再批；不把模拟当实测；不把评测题当训练数据；不把闭源 API 输出当训练数据；本 box 不下载 ~62GB 权重。
