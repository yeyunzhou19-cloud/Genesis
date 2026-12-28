# 负责人决定：Genesis Core 切换至 Gemma 4 31B（2026-12-29）

记录时间：2026-12-29（Asia/Shanghai）

## 负责人原话与步骤

此前（同日）曾指定 `openai/gpt-oss-120b` 为第一代底座。

随后负责人粘贴了关于 Claude 判断力培养与 Gemma 4 31B 的建议，并列出六步：

1. 部署 Gemma 4 31B IT。
2. 完成原始能力评测。
3. 引入 Gemma 4 31B Base。
4. 开展自主后训练与蒸馏。
5. 开展强化学习。
6. 发布 Genesis 1.0。

助手请求确认时，负责人回复：**「改」**（消息 [pt50u]）。按约定，将此视为切换底座到 Gemma 4 31B，并按上述六步推进。

## 新决定

- **正式底座路线**：`google/gemma-4-31B-it`（先部署与原始评测）→ `google/gemma-4-31B`（Base，后训练）→ 后训练 / 蒸馏 / RL → Genesis Core 1.0
- **上一底座**：`openai/gpt-oss-120b` **暂停作为正式底座**，完整保留为对照与工程资产（分支 `research/genesis-gpt-oss-120b-baseline` 及其全部代码、文档、测试）。**不删除**。
- 这是负责人路线变更，**不是**能力评测排名。目前仍无任何候选的 Genesis 能力分数。

## 官方元数据核验（2026-12-29，未下载权重）

| 项 | gemma-4-31B-it | gemma-4-31B |
| --- | --- | --- |
| HF id | google/gemma-4-31B-it | google/gemma-4-31B |
| revision SHA | `842da3794eaa0b77d5f08bae87a17459d91ff475` | `5bbc2fb1c1b2c611d06e3d9f23c170ba21659d89` |
| gated | false | false |
| license | apache-2.0 | apache-2.0 |
| license_link | https://ai.google.dev/gemma/docs/gemma_4_license | 同左 |
| 商用 / 修改 / 再分发 | Apache-2.0 允许（再分发保留声明） | 同左 |
| safetensors | 2 分片，合计 62,546,338,248 字节（~62.55 GB / ~58.25 GiB） | 同体量 |
| 架构 | Gemma4ForConditionalGeneration，稠密（enable_moe_block=false），bfloat16 | 同族 Base |
| 证据标签 | 厂商公开数据 | 厂商公开数据 |

证据文件：`evidence/hf-snapshots/google__gemma-4-31B-it.json`、`google__gemma-4-31B.json`。

## 工作分支

- 新建：`research/genesis-gemma-4-31b`（从 `research/genesis-gpt-oss-120b-baseline` @ `49999d4` 分出）
- 不改 main（`2a5d5e2`）
- 不改写 / 不 force-push `research/genesis-gpt-oss-120b-baseline`

## 尚未做

- 未下载权重（本 box 约 57G 可用，不足以安全存放 ~62GB + 余量）
- 未真实部署，未跑 Quick60/Full300
- 无能力分数；基线记录留空直至真实 Gemma 跑分
