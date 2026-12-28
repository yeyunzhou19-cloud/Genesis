# MODEL_CARD — Genesis 选用底座（Gemma 4 31B）

## 当前正式底座（阶段 1）

- id：`google/gemma-4-31B-it`
- revision：`842da3794eaa0b77d5f08bae87a17459d91ff475`
- license：Apache-2.0（https://ai.google.dev/gemma/docs/gemma_4_license）
- gated：false
- 用途：部署与原始能力评测

## 后训练底座（阶段 3）

- id：`google/gemma-4-31B`
- revision：`5bbc2fb1c1b2c611d06e3d9f23c170ba21659d89`
- license：同上
- 用途：自主后训练起点

## 结构摘要（厂商公开 config；2026-12-29 拉取）

- `Gemma4ForConditionalGeneration` / `model_type: gemma4`
- 稠密：`enable_moe_block: false`
- dtype：bfloat16
- text：hidden_size=5376，intermediate_size=21504，混合 sliding/full attention
- 多模态：image-text-to-text（本阶段 Genesis 评测以文本为主）

## 能力分数

- **无**。Quick60/Full300 基线留空，直至真实本地端点跑分。
- 模拟结果不得记入正式基线。

## 对照资产

- `openai/gpt-oss-120b` 工程完整保留于 `gpt-oss-120b/`。
