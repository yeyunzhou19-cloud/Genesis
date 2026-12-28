# 负责人决定：Genesis Core 直接使用 GPT-OSS-120B（2026-12-29）

记录时间：2026-12-29 06:15 前后（Asia/Shanghai）

负责人原话：

- “决定了直接用gptoss”
- “120b”

据此，Genesis Core 的核心模型由负责人指定为 `openai/gpt-oss-120b`，即正式候选 C。这是负责人决定，不是能力评测得出的排名。

## 决定的范围

- 选定模型：`openai/gpt-oss-120b`
- 不是同系列的 `openai/gpt-oss-20b`
- 此前补充对照（Olmo-3.1-32B-Instruct、Qwen3.8-27B、gemma-4-31B-it、GLM-4.7-Flash）没有被选为正式核心
- 正式候选登记本身不改写；本文件记录负责人的最终指定

## 已知条件（沿用此前登记，未重新实测）

- 许可：Apache-2.0。权重可下载，gated=false。允许本地部署、商用、微调、修改和再分发，再分发时保留 Apache 声明。
- 开放程度：开放权重。训练代码和训练数据未完整公开，不能从零独立复现训练。按“训练全过程都公开”理解的完全开源，它不满足。
- 权重：HF 根目录 MXFP4 分片合计约 65.25 GB。总参数约 117B，每个 token 约激活 5.1B。
- 上下文：131072。仅文本。调用需 Harmony 消息格式。
- base：仅后训练版，未找到独立 base。继续预训练在许可上允许，工程路径尚未验证。
- 登记 revision：`b5c939de8f754692c1647ca79fbf85e8c1e70f8a`

## 尚未做

- 没有下载权重，没有部署，没有开始后训练或蒸馏。
- 没有任何候选完成 Genesis 能力评测，因此没有能力分数。
- 当前网吧电脑的 RTX 5060 8GB 装不下约 65 GB 的权重。本地部署指自行部署权重，不表示这台电脑能运行它。
- 未改 main，未改其他开发分支，未动 Round4 训练。

## 历史来源说明（本分支）

本文件从 `research/genesis-core-benchmark-v1` 提交 `cdf919cf2cbced4737a47d2fcf3857b13d32d46d` **复制**到本分支 `research/genesis-gpt-oss-120b-baseline`，未做 merge、未改写历史。
原评测分支仍保留该提交；两边历史并行保留。
