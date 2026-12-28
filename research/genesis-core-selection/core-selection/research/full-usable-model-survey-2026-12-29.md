# Genesis Core 可用开放权重模型全面调研（2026-12-29）

- 调研时间：2026-12-29 04:47–05:10（Asia/Shanghai）
- 分支：`research/genesis-core-benchmark-v1`，只新增本调研文件，不改正式候选。
- 证据标签：本次读取 Hugging Face 元数据、config、许可证原文和公开托管目录，属于**已实际执行**的公开资料核对；参数、上下文、许可条款属于**厂商公开数据**。
- **没有任何模型在本次被调用，也没有任何 Genesis 能力分数。** 未充值、未注册、未租 GPU、未使用已保存的 API 密钥。
- 本文件不构成法律意见。

## 1. 调研边界

“所有能用的模型”不能指 Hugging Face 上所有上传。本次边界定义为：

1. 任务书点名的系列在官方 Hugging Face 组织下的当前开放权重文本/Agent 模型及主要变体：Qwen、DeepSeek、GLM（zai-org）、MiniMax、Kimi（moonshotai）、Mistral、NVIDIA Nemotron、Google Gemma、OpenAI GPT-OSS。
2. 其他在 2026-12-29 公开托管目录（OpenRouter、NanoGPT、PPIO、硅基流动中国站、Featherless）或官方组织中出现的、明显面向通用推理或 Agent 的开放权重模型：Meta Muse、Meta Llama、inclusionAI Ling、小米 MiMo、腾讯混元 Hy、阶跃星辰 Step、百度 ERNIE、Liquid AI、IBM Granite、Allen AI Olmo、ServiceNow Apriel、LG EXAONE、上海 AI Lab、Cohere、字节 Seed-OSS、美团 LongCat、Thinking Machines Inkling。
3. “能用”分两种判断，分别记录：
   - 自托管：官方权重能否下载，许可能否商用、微调和再分发。
   - 在线调用：精确模型是否出现在公开托管目录。目录列出只说明“列出”，**不等于已实际调用成功**。
4. 体积只记录，不因体积大就把模型从调研中删除；体积影响以后自托管和后训练。

排除项：

- 非官方的 uncensored、abliterated、roleplay、社区微调、社区量化（GGUF/AWQ/FP8/NVFP4 重打包）。
- 嵌入、重排、ASR、TTS、OCR、图像/视频生成、安全分类等非通用文本/Agent 模型。
- 医学、生物、机器人、GUI 专用等垂直模型。
- 同一模型的 BF16 与量化副本只取一个代表。
- 只有托管 API、没有公开官方权重的模型，单列为“非开放权重”，不计入可用开放权重。
- 各系列更早的历史版本（如 Qwen3、Qwen2.5、GLM-4.x、Llama 3.x 的多数型号）没有逐一展开；只保留仍在目录中且有代表性的。

## 2. 数据来源与方法

| 来源 | 读取内容 | 结果 |
| --- | --- | --- |
| Hugging Face API `/api/models?author=...` | 27 个官方组织的模型列表 | 已实际执行 |
| Hugging Face API `/api/models/{id}?blobs=true` | 许可标签、gated、创建日期、文件大小、safetensors 参数量 | 已实际执行 |
| Hugging Face `config.json` | `max_position_embeddings` | 已实际执行 |
| Hugging Face 仓库 LICENSE 文件 | 自定义许可条款 | 已实际执行（Muse、Llama 原文 403/401 未读到） |
| Hugging Face 权重文件 HEAD | 只看状态码，不下载权重 | 已实际执行 |
| OpenRouter `/api/v1/models` | 491 个模型，含 `hugging_face_id` 与 `is_open_weight` | 已实际执行 |
| NanoGPT `/api/v1/models` | 603 个模型 | 已实际执行 |
| PPIO `/openai/v1/models` | 60 个模型 | 已实际执行 |
| 硅基流动中国站 `/api/models` | 86 个模型 | 已实际执行 |
| Featherless `/v1/models/{id}` | 按 HF id 逐个查询是否列出（公开列表分页接口忽略搜索参数，总量约 5.6 万） | 已实际执行 |

人民币友好路径沿用既有记录 `hardware/rmb-hosted-options-2026-12-29.md`：PPIO 支持支付宝；Featherless 账单说明列出支付宝和微信支付；OpenRouter 在账单国家等条件满足时有支付宝；硅基流动中国站以人民币标价。这些都**尚未用账户核实**。NanoGPT 只列加密货币和银行卡。

## 3. 统计

- 纳入逐项记录的模型：101 个（含正式候选相关 6 行：A 的指令版与 base 版，以及 B、C、D、E）。
- 可用：68；有条件可用：30；不可用：3。
- 另列非开放权重或排除项：5 条。
- 正式五席不变：A Gemma 4 12B、B Cascade-3 30B-A3B、C GPT-OSS-120B、D Qwen4-35B-A3B、E Gemma 4 E2B-it。本调研不新增第六个正式候选。

按系列：Google Gemma 7；NVIDIA Nemotron 10；OpenAI GPT-OSS 2；Qwen 13；DeepSeek 8；GLM 7；MiniMax 4；Kimi 6；Mistral 8；Meta Muse 3；Meta Llama 3；inclusionAI Ling 4；Xiaomi MiMo 4；腾讯混元 3；阶跃星辰 Step 2；百度 ERNIE 1；Liquid AI 2；IBM Granite 2；Allen AI Olmo 1；ServiceNow Apriel 1；LG EXAONE 1；上海 AI Lab 1；Cohere 2；字节 Seed 1；美团 LongCat 2；Thinking Machines 3。

判定口径：

- **可用**：官方权重可下载，许可为 Apache-2.0、MIT 或 OpenMDW-1.1 这类允许商用、修改和再分发的许可。体积大仍算可用，但注明自托管成本。
- **有条件可用**：自定义许可带收入、MaaS、署名或用途条件；或本地区无法下载权重但在线目录列出；或 Preview；或需要申请访问。
- **不可用**：许可限非商业或研究预览，或需要申请且本地区不可下载并且许可不明。

## 4. 正式候选（状态不变）

| 席位 | model_id | 许可 | 权重 GB | 在线目录 | 判定 |
| --- | --- | --- | --- | --- | --- |
| 正式 A（指令版） | `google/gemma-4-12B-it` | Apache-2.0 | 23.9 | NanoGPT: gemma-4-12b-it | 可用 |
| 正式 B | `nvidia/Nemotron-Labs-Cascade-3-30B-A3B` | OpenMDW-1.1 | 63.2 | Featherless: nvidia/Nemotron-Labs-Cascade-3-30B-A3B | 可用 |
| 正式 C | `openai/gpt-oss-120b` | Apache-2.0 | 65.2 | OpenRouter: openai/gpt-oss-120b；NanoGPT: openai/gpt-oss-120b, TEE/gpt-oss-120b；Featherless: openai/gpt-oss-120b | 可用 |
| 正式 D | `Qwen/Qwen4-35B-A3B` | Apache-2.0 | 113.6 | OpenRouter: qwen/qwen4-35b-a3b；NanoGPT: qwen/qwen4-35b-a3b；PPIO: qwen/qwen4-35b-a3b；Featherless: Qwen/Qwen4-35B-A3B | 可用 |
| 正式 E | `google/gemma-4-E2B-it` | Apache-2.0 | 10.2 | Featherless: google/gemma-4-E2B-it | 可用 |
| 正式 A（base 版） | `google/gemma-4-12B` | Apache-2.0 | 23.9 | 五个目录均未找到 | 可用 |

## 5. 全部模型总表

权重大小为 HF 文件元数据中仓库根目录权重文件合计，单位十进制 GB。参数量为 HF safetensors 记录值，可能包含嵌入或多模态部分，与名称中的标称值不一定相同。上下文为 config 的 `max_position_embeddings`，部分模型卡另写可扩展长度。

| # | model_id | 系列 | 正式状态 | 许可 | 权重可下载 | 参数量 | 激活参数 | 权重 GB | 上下文 | 模态 | 托管目录 | 判定 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `google/gemma-4-12B-it` | Google Gemma | 正式 A（指令版） | Apache-2.0 | 是（HF 元数据 gated=false） | 12.0B（HF 记录） | 稠密，约 12B | 23.9 | 262,144（config） | 文本+图像+音频+视频（any-to-any） | NanoGPT: gemma-4-12b-it | 可用 |
| 2 | `nvidia/Nemotron-Labs-Cascade-3-30B-A3B` | NVIDIA Nemotron | 正式 B | OpenMDW-1.1 | 是（HF 元数据 gated=false） | 31.6B（HF 记录） | 约 3B（模型卡） | 63.2 | 1,048,576（config） | 文本 | Featherless: nvidia/Nemotron-Labs-Cascade-3-30B-A3B | 可用 |
| 3 | `openai/gpt-oss-120b` | OpenAI GPT-OSS | 正式 C | Apache-2.0 | 是（HF 元数据 gated=false） | 116.8B（HF 记录） | 5.1B（模型卡） | 65.2 | 131,072（config） | 文本 | OpenRouter: openai/gpt-oss-120b；NanoGPT: openai/gpt-oss-120b, TEE/gpt-oss-120b；Featherless: openai/gpt-oss-120b | 可用 |
| 4 | `Qwen/Qwen4-35B-A3B` | Qwen | 正式 D | Apache-2.0 | 是（HF 元数据 gated=false） | 56.8B（HF 记录） | 名称标 A3B，约 3B | 113.6 | 1,048,576（config） | 文本+图像 | OpenRouter: qwen/qwen4-35b-a3b；NanoGPT: qwen/qwen4-35b-a3b；PPIO: qwen/qwen4-35b-a3b；Featherless: Qwen/Qwen4-35B-A3B | 可用 |
| 5 | `google/gemma-4-E2B-it` | Google Gemma | 正式 E | Apache-2.0 | 是（HF 元数据 gated=false） | 5.1B（HF 记录） | 名称 E2B，有效参数约 2B（厂商命名） | 10.2 | 131,072（config） | 文本+图像+音频+视频（any-to-any） | Featherless: google/gemma-4-E2B-it | 可用 |
| 6 | `google/gemma-4-31B-it` | Google Gemma | 非正式 | Apache-2.0 | 是（HF 元数据 gated=false） | 31.3B（HF 记录） | 稠密，约 31B | 62.5 | 262,144（config） | 文本+图像 | OpenRouter: google/gemma-4-31b-it, google/gemma-4-31b-it:free；NanoGPT: TEE/gemma-4-31b-it, google/gemma-4-31b-it；Featherless: google/gemma-4-31B-it | 可用 |
| 7 | `google/gemma-4-26B-A4B-it` | Google Gemma | 非正式 | Apache-2.0 | 是（HF 元数据 gated=false） | 25.8B（HF 记录） | 约 4B（名称 A4B） | 51.6 | 262,144（config） | 文本+图像 | OpenRouter: google/gemma-4-26b-a4b-it, google/gemma-4-26b-a4b-it:free；NanoGPT: google/gemma-4-26b-a4b-it；Featherless: google/gemma-4-26B-A4B-it | 可用 |
| 8 | `google/gemma-4-E4B-it` | Google Gemma | 非正式 | Apache-2.0 | 是（HF 元数据 gated=false） | 8.0B（HF 记录） | 名称 E4B | 16.0 | 131,072（config） | 文本+图像+音频+视频（any-to-any） | Featherless: google/gemma-4-E4B-it | 可用 |
| 9 | `google/gemma-4-12B` | Google Gemma | 正式 A（base 版） | Apache-2.0 | 是（HF 元数据 gated=false） | 12.0B（HF 记录） | 稠密，约 12B | 23.9 | 262,144（config） | 文本+图像+音频+视频（any-to-any） | 五个目录均未找到 | 可用 |
| 10 | `google/gemma-4-E2B` | Google Gemma | 非正式（E 的 base） | Apache-2.0 | 是（HF 元数据 gated=false） | 5.1B（HF 记录） | 名称 E2B | 10.2 | 131,072（config） | 文本+图像+音频+视频（any-to-any） | Featherless: google/gemma-4-E2B | 可用 |
| 11 | `openai/gpt-oss-20b` | OpenAI GPT-OSS | 非正式 | Apache-2.0 | 是（HF 元数据 gated=false） | 20.9B（HF 记录） | 3.6B（模型卡） | 13.8 | 131,072（config） | 文本 | OpenRouter: openai/gpt-oss-20b；NanoGPT: openai/gpt-oss-20b；Featherless: openai/gpt-oss-20b | 可用 |
| 12 | `Qwen/Qwen3.8-27B` | Qwen | 非正式 | Apache-2.0 | 是（HF 元数据 gated=false） | 27.8B（HF 记录） | 稠密，约 27.8B | 55.6 | 262,144（config） | 文本+图像 | OpenRouter: qwen/qwen3.8-27b；NanoGPT: qwen/qwen3.8-27b, TEE/qwen3.8-27b；PPIO: qwen/qwen3.8-27b；SiliconFlow: Qwen/Qwen3.8-27B；Featherless: Qwen/Qwen3.8-27B | 可用 |
| 13 | `Qwen/Qwen3.6-27B` | Qwen | 非正式 | Apache-2.0 | 是（HF 元数据 gated=false） | 27.8B（HF 记录） | 稠密，约 27.8B | 55.6 | 262,144（config） | 文本+图像 | OpenRouter: qwen/qwen3.6-27b；NanoGPT: TEE/qwen3.6-27b, qwen/qwen3.6-27b；PPIO: qwen/qwen3.6-27b；SiliconFlow: Qwen/Qwen3.6-27B；Featherless: Qwen/Qwen3.6-27B | 可用 |
| 14 | `Qwen/Qwen3.6-35B-A3B` | Qwen | 非正式 | Apache-2.0 | 是（HF 元数据 gated=false） | 36.0B（HF 记录） | 名称标 A3B | 71.9 | 262,144（config） | 文本+图像 | OpenRouter: qwen/qwen3.6-35b-a3b；NanoGPT: qwen/qwen3.6-35b-a3b, TEE/qwen3.6-35b-a3b；PPIO: qwen/qwen3.6-35b-a3b；SiliconFlow: Qwen/Qwen3.6-35B-A3B；Featherless: Qwen/Qwen3.6-35B-A3B | 可用 |
| 15 | `Qwen/Qwen3.5-27B` | Qwen | 非正式 | Apache-2.0 | 是（HF 元数据 gated=false） | 27.8B（HF 记录） | 稠密 | 55.6 | 262,144（config） | 文本+图像 | OpenRouter: qwen/qwen3.5-27b；NanoGPT: qwen/qwen3.5-27b；PPIO: qwen/qwen3.5-27b；SiliconFlow: Qwen/Qwen3.5-27B；Featherless: Qwen/Qwen3.5-27B | 可用 |
| 16 | `Qwen/Qwen3.5-35B-A3B` | Qwen | 非正式 | Apache-2.0 | 是（HF 元数据 gated=false） | 36.0B（HF 记录） | 名称标 A3B | 71.9 | 262,144（config） | 文本+图像 | OpenRouter: qwen/qwen3.5-35b-a3b；NanoGPT: qwen/qwen3.5-35b-a3b；PPIO: qwen/qwen3.5-35b-a3b；SiliconFlow: Qwen/Qwen3.5-35B-A3B | 可用 |
| 17 | `Qwen/Qwen3.5-9B` | Qwen | 非正式 | Apache-2.0 | 是（HF 元数据 gated=false） | 9.7B（HF 记录） | 稠密，约 9.7B | 19.3 | 262,144（config） | 文本+图像 | OpenRouter: qwen/qwen3.5-9b；NanoGPT: qwen/qwen3.5-9b；SiliconFlow: Qwen/Qwen3.5-9B；Featherless: Qwen/Qwen3.5-9B | 可用 |
| 18 | `Qwen/Qwen3.5-122B-A10B` | Qwen | 非正式 | Apache-2.0 | 是（HF 元数据 gated=false） | 125.1B（HF 记录） | 名称标 A10B | 250.2 | 262,144（config） | 文本+图像 | OpenRouter: qwen/qwen3.5-122b-a10b；NanoGPT: qwen/qwen3.5-122b-a10b；PPIO: qwen/qwen3.5-122b-a10b | 可用 |
| 19 | `Qwen/Qwen3.5-397B-A17B` | Qwen | 非正式 | Apache-2.0 | 是（HF 元数据 gated=false） | 403.4B（HF 记录） | 名称标 A17B | 806.8 | 262,144（config） | 文本+图像 | OpenRouter: qwen/qwen3.5-397b-a17b；NanoGPT: qwen/qwen3.5-397b-a17b；PPIO: qwen/qwen3.5-397b-a17b；Featherless: Qwen/Qwen3.5-397B-A17B | 可用 |
| 20 | `Qwen/Qwen3-Coder-Next` | Qwen | 非正式 | Apache-2.0 | 是（HF 元数据 gated=false） | 79.7B（HF 记录） | 3B 激活 / 80B 总（模型卡） | 159.4 | 262,144（config） | 文本 | OpenRouter: qwen/qwen3-coder-next；NanoGPT: TEE/qwen3-coder-next, qwen/qwen3-coder-next；Featherless: Qwen/Qwen3-Coder-Next | 可用 |
| 21 | `Qwen/Qwen-AgentWorld-35B-A3B` | Qwen | 非正式 | Apache-2.0 | 是（HF 元数据 gated=false） | 34.7B（HF 记录） | 名称标 A3B | 69.3 | 262,144（config） | 文本 | Featherless: Qwen/Qwen-AgentWorld-35B-A3B | 可用 |
| 22 | `Qwen/Qwen3.8-2.4T-A95B` | Qwen | 非正式 | Qwen3.8-Max License（自定义） | 是（gated=false） | 2446.2B（HF 记录） | 名称标 A95B | 4892.4 | 262,144（config） | 文本 | OpenRouter: qwen/qwen3.8-2.4t-a95b；PPIO: qwen/qwen3.8-2.4t-a95b；Featherless: Qwen/Qwen3.8-2.4T-A95B | 有条件可用 |
| 23 | `Qwen/Qwen3.8-Flash-Next` | Qwen | 非正式 | Qwen Community License 1.0（自定义） | 是（gated=false） | 180.0B（HF 记录） | 未稳定提取 | 360.0 | 262,144（config） | 文本+图像 | Featherless: Qwen/Qwen3.8-Flash-Next | 有条件可用 |
| 24 | `deepseek-ai/DeepSeek-V4.1-Flash-1214` | DeepSeek | 非正式 | MIT | 是（HF 元数据 gated=false） | 763.2B（HF 记录） | 未稳定提取 | 510.3 | 1,048,576（config） | 文本+图像 | OpenRouter: deepseek/deepseek-v4.1-flash-1214；NanoGPT: deepseek/deepseek-v4.1-flash-1214, TEE/deepseek-v4.1-flash-1214；PPIO: deepseek/deepseek-v4.1-flash-1214；Featherless: deepseek-ai/DeepSeek-V4.1-Flash-1214 | 可用 |
| 25 | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | DeepSeek | 非正式 | MIT | 是（HF 元数据 gated=false） | 763.2B（HF 记录） | 未稳定提取 | 510.3 | 1,048,576（config） | 文本+图像 | OpenRouter: deepseek/deepseek-v4.1-flash-1017；NanoGPT: deepseek/deepseek-v4.1-flash-1017；Featherless: deepseek-ai/DeepSeek-V4.1-Flash-1017 | 可用 |
| 26 | `deepseek-ai/DeepSeek-V4.1-Flash` | DeepSeek | 非正式 | MIT | 是（HF 元数据 gated=false） | 763.2B（HF 记录） | 未稳定提取 | 510.3 | 1,048,576（config） | 文本+图像 | OpenRouter: deepseek/deepseek-v4.1-flash；NanoGPT: deepseek/deepseek-v4.1-flash, TEE/deepseek-v4.1-flash；PPIO: deepseek/deepseek-v4.1-flash；SiliconFlow: deepseek-ai/DeepSeek-V4.1-Flash；Featherless: deepseek-ai/DeepSeek-V4.1-Flash | 可用 |
| 27 | `deepseek-ai/DeepSeek-V4-Flash-0731` | DeepSeek | 非正式 | MIT | 是（HF 元数据 gated=false） | 304.2B（HF 记录） | 未稳定提取 | 166.9 | 1,048,576（config） | 文本 | OpenRouter: deepseek/deepseek-v4-flash-0731；NanoGPT: deepseek/deepseek-v4-flash-0731；PPIO: deepseek/deepseek-v4-flash-0731；Featherless: deepseek-ai/DeepSeek-V4-Flash-0731 | 可用 |
| 28 | `deepseek-ai/DeepSeek-V4-Flash` | DeepSeek | 非正式 | MIT | 是（HF 元数据 gated=false） | 290.9B（HF 记录） | 未稳定提取 | 159.6 | 1,048,576（config） | 文本 | OpenRouter: deepseek/deepseek-v4-flash；NanoGPT: deepseek/deepseek-v4-flash；SiliconFlow: deepseek-ai/DeepSeek-V4-Flash；Featherless: deepseek-ai/DeepSeek-V4-Flash | 可用 |
| 29 | `deepseek-ai/DeepSeek-V4-Pro-0813` | DeepSeek | 非正式 | MIT | 是（HF 元数据 gated=false） | 1650.5B（HF 记录） | 未稳定提取 | 892.7 | 1,048,576（config） | 文本 | OpenRouter: deepseek/deepseek-v4-pro-0813；NanoGPT: deepseek/deepseek-v4-pro-0813；PPIO: deepseek/deepseek-v4-pro-0813；Featherless: deepseek-ai/DeepSeek-V4-Pro-0813 | 可用 |
| 30 | `deepseek-ai/DeepSeek-V4-Pro` | DeepSeek | 非正式 | MIT | 是（HF 元数据 gated=false） | 1598.8B（HF 记录） | 未稳定提取 | 864.7 | 1,048,576（config） | 文本 | OpenRouter: deepseek/deepseek-v4-pro；PPIO: deepseek/deepseek-v4-pro；SiliconFlow: deepseek-ai/DeepSeek-V4-Pro；Featherless: deepseek-ai/DeepSeek-V4-Pro | 可用 |
| 31 | `deepseek-ai/DeepSeek-V3.2` | DeepSeek | 非正式 | MIT | 是（HF 元数据 gated=false） | 685.4B（HF 记录） | 未稳定提取 | 689.5 | 163,840（config） | 文本 | OpenRouter: deepseek/deepseek-v3.2；NanoGPT: deepseek/deepseek-v3.2；SiliconFlow: Pro/deepseek-ai/DeepSeek-V3.2, deepseek-ai/DeepSeek-V3.2；Featherless: deepseek-ai/DeepSeek-V3.2 | 可用 |
| 32 | `zai-org/GLM-5.3-Flash` | GLM | 非正式 | MIT | 是（HF 元数据 gated=false） | 321.3B（HF 记录） | 18B 激活（模型卡） | 328.3 | 1,048,576（config） | 文本+图像 | OpenRouter: z-ai/glm-5.3-flash；NanoGPT: z-ai/glm-5.3-flash, TEE/glm-5.3-flash；PPIO: zai-org/glm-5.3-flash；SiliconFlow: zai-org/GLM-5.3-Flash；Featherless: zai-org/GLM-5.3-Flash | 可用 |
| 33 | `zai-org/GLM-5.4` | GLM | 非正式 | GLM-5.4 License（自定义） | 是（gated=false） | 754.0B（HF 记录） | 未稳定提取 | 780.2 | 1,048,576（config） | 文本 | OpenRouter: z-ai/glm-5.4；NanoGPT: z-ai/glm-5.4；PPIO: zai-org/glm-5.4；Featherless: zai-org/GLM-5.4 | 有条件可用 |
| 34 | `zai-org/GLM-5.3` | GLM | 非正式 | GLM-5.3 License（自定义） | 是（gated=false） | 753.3B（HF 记录） | 未稳定提取 | 755.6 | 1,048,576（config） | 文本 | OpenRouter: z-ai/glm-5.3, z-ai/glm-5.3:free；NanoGPT: z-ai/glm-5.3, TEE/glm-5.3；PPIO: zai-org/glm-5.3；SiliconFlow: zai-org/GLM-5.3；Featherless: zai-org/GLM-5.3 | 有条件可用 |
| 35 | `zai-org/GLM-5.2` | GLM | 非正式 | MIT | 是（HF 元数据 gated=false） | 753.3B（HF 记录） | 未稳定提取 | 1506.7 | 1,048,576（config） | 文本 | OpenRouter: z-ai/glm-5.2；NanoGPT: z-ai/glm-5.2, TEE/glm-5.2；PPIO: zai-org/glm-5.2；SiliconFlow: zai-org/GLM-5.2；Featherless: zai-org/GLM-5.2 | 可用 |
| 36 | `zai-org/GLM-5.1` | GLM | 非正式 | MIT | 是（HF 元数据 gated=false） | 753.9B（HF 记录） | 未稳定提取 | 1507.7 | 202,752（config） | 文本 | OpenRouter: z-ai/glm-5.1；NanoGPT: z-ai/glm-5.1；PPIO: zai-org/glm-5.1 | 可用 |
| 37 | `zai-org/GLM-5` | GLM | 非正式 | MIT | 是（HF 元数据 gated=false） | 753.9B（HF 记录） | 未稳定提取 | 1507.7 | 202,752（config） | 文本 | OpenRouter: z-ai/glm-5；NanoGPT: z-ai/glm-5；PPIO: zai-org/glm-5 | 可用 |
| 38 | `zai-org/GLM-4.7-Flash` | GLM | 非正式 | MIT | 是（HF 元数据 gated=false） | 31.2B（HF 记录） | 未稳定提取 | 62.4 | 202,752（config） | 文本 | OpenRouter: z-ai/glm-4.7-flash；NanoGPT: z-ai/glm-4.7-flash；PPIO: zai-org/glm-4.7-flash；Featherless: zai-org/GLM-4.7-Flash | 可用 |
| 39 | `MiniMaxAI/MiniMax-M3.1-Flash` | MiniMax | 非正式 | MiniMax Community License | 是（gated=false） | 220.5B（HF 记录） | 未稳定提取 | 250.1 | 1,048,576（config） | 文本+图像 | OpenRouter: minimax/minimax-m3.1-flash；NanoGPT: minimax/minimax-m3.1-flash；PPIO: minimax/minimax-m3.1-flash；Featherless: MiniMaxAI/MiniMax-M3.1-Flash | 有条件可用 |
| 40 | `MiniMaxAI/MiniMax-M3` | MiniMax | 非正式 | MiniMax Community License | 是（gated=false） | 427.0B（HF 记录） | 约 23B 激活 / 约 428B 总（模型卡） | 854.2 | 1,048,576（config） | 文本+图像 | OpenRouter: minimax/minimax-m3；NanoGPT: minimax/minimax-m3；PPIO: minimax/minimax-m3；Featherless: MiniMaxAI/MiniMax-M3 | 有条件可用 |
| 41 | `MiniMaxAI/MiniMax-M2.7` | MiniMax | 非正式 | Non-Commercial License | 是（gated=false） | 228.7B（HF 记录） | 未稳定提取 | 230.1 | 204,800（config） | 文本 | OpenRouter: minimax/minimax-m2.7；NanoGPT: minimax/minimax-m2.7；PPIO: minimax/minimax-m2.7；Featherless: MiniMaxAI/MiniMax-M2.7 | 不可用 |
| 42 | `MiniMaxAI/MiniMax-M2.5` | MiniMax | 非正式 | MiniMax Model License（modified-mit） | 是（gated=false） | 228.7B（HF 记录） | 未稳定提取 | 230.1 | 196,608（config） | 文本 | OpenRouter: minimax/minimax-m2.5；NanoGPT: minimax/minimax-m2.5；PPIO: minimax/minimax-m2.5；Featherless: MiniMaxAI/MiniMax-M2.5 | 有条件可用 |
| 43 | `moonshotai/Kimi-K3.1-Pro` | Kimi | 非正式 | Kimi K3.1-Pro License | 是（gated=false） | 2780.1B（HF 记录） | 未稳定提取 | 1561.3 | 1,048,576（config） | 文本+图像 | OpenRouter: moonshotai/kimi-k3.1-pro；NanoGPT: moonshotai/kimi-k3.1-pro, TEE/kimi-k3.1-pro；PPIO: moonshotai/kimi-k3.1-pro；Featherless: moonshotai/Kimi-K3.1-Pro | 有条件可用 |
| 44 | `moonshotai/Kimi-K3` | Kimi | 非正式 | Kimi K3 License | 是（gated=false） | 2779.9B（HF 记录） | 未稳定提取 | 1560.9 | 1,048,576（config） | 文本+图像 | OpenRouter: moonshotai/kimi-k3；NanoGPT: moonshotai/kimi-k3；PPIO: moonshotai/kimi-k3；Featherless: moonshotai/Kimi-K3 | 有条件可用 |
| 45 | `moonshotai/Kimi-K2.7-Code` | Kimi | 非正式 | Modified MIT | 是（gated=false） | 1026.9B（HF 记录） | 未稳定提取 | 595.2 | 262,144（config） | 文本+图像 | OpenRouter: moonshotai/kimi-k2.7-code；NanoGPT: moonshotai/kimi-k2.7-code；PPIO: moonshotai/kimi-k2.7-code；SiliconFlow: moonshotai/Kimi-K2.7-Code；Featherless: moonshotai/Kimi-K2.7-Code | 有条件可用 |
| 46 | `moonshotai/Kimi-K2.6` | Kimi | 非正式 | Modified MIT | 是（gated=false） | 1026.9B（HF 记录） | 未稳定提取 | 595.2 | 262,144（config） | 文本+图像 | OpenRouter: moonshotai/kimi-k2.6；NanoGPT: moonshotai/kimi-k2.6；PPIO: moonshotai/kimi-k2.6；SiliconFlow: Pro/moonshotai/Kimi-K2.6；Featherless: moonshotai/Kimi-K2.6 | 有条件可用 |
| 47 | `moonshotai/Kimi-K2.5` | Kimi | 非正式 | Modified MIT | 是（gated=false） | 1026.9B（HF 记录） | 未稳定提取 | 595.2 | 262,144（config） | 文本+图像 | OpenRouter: moonshotai/kimi-k2.5；NanoGPT: moonshotai/kimi-k2.5；PPIO: moonshotai/kimi-k2.5；Featherless: moonshotai/Kimi-K2.5 | 有条件可用 |
| 48 | `moonshotai/Kimi-Linear-48B-A3B-Instruct` | Kimi | 非正式 | MIT | 是（HF 元数据 gated=false） | 49.1B（HF 记录） | 名称标 A3B | 98.2 | 未取得 | 文本 | 五个目录均未找到 | 可用 |
| 49 | `mistralai/NemoChonk-Nano-95B-A7B-Preview` | Mistral | 非正式 | Mistral 5 Ecosystem Open-Weight License | 是（gated=false；文件为 consolidated 格式） | 名称标 95B-A7B | 6.7B（模型卡） | 63.3 | 1M（模型卡） | 文本+图像 | OpenRouter: mistralai/mistral-5-nano；NanoGPT: mistralai/mistral-5-nano | 有条件可用 |
| 50 | `mistralai/NemoChonk-Flash-422B-A24B-Preview` | Mistral | 非正式 | Mistral 5 Ecosystem Open-Weight License | 是（gated=false；文件为 consolidated 格式） | 名称标 422B-A24B | 24.1B（模型卡） | 258.3 | 1M（模型卡） | 文本+图像 | OpenRouter: mistralai/mistral-5-flash；NanoGPT: mistralai/mistral-5-flash | 有条件可用 |
| 51 | `mistralai/Mistral-Large-4-1T-A52B` | Mistral | 非正式 | Mistral Ecosystem Open-Weight License | 是（gated=false） | 名称标 1T-A52B | 约 52B（模型卡） | 1060.6 | 1,048,576（config） | 文本+图像 | OpenRouter: mistralai/mistral-large-4-0；NanoGPT: mistralai/mistral-large-4 | 有条件可用 |
| 52 | `mistralai/Mistral-Medium-3.5-128B` | Mistral | 非正式 | Modified MIT License | 是（gated=false） | 127.7B（HF 记录） | 稠密 | 133.6 | 262,144（config） | 未标注 | Featherless: mistralai/Mistral-Medium-3.5-128B | 有条件可用 |
| 53 | `mistralai/Devstral-2-123B-Instruct-2512` | Mistral | 非正式 | Modified MIT License | 是（gated=false） | 125.0B（HF 记录） | 稠密 | 128.2 | 262,144（config） | 未标注 | NanoGPT: mistralai/devstral-2-123b-instruct-2512 | 有条件可用 |
| 54 | `mistralai/Mistral-Small-4-119B-2603` | Mistral | 非正式 | Apache-2.0 | 是（HF 元数据 gated=false） | 119.4B（HF 记录） | 未稳定提取 | 120.9 | 1,048,576（config） | 未标注 | NanoGPT: mistralai/mistral-small-4-119b-2603 | 可用 |
| 55 | `mistralai/Leanstral-1.5-119B-A6B` | Mistral | 非正式 | Apache-2.0 | 是（gated=false；consolidated 格式） | 名称标 119B-A6B | 名称标 A6B | 120.9 | 未取得 | 未标注 | 五个目录均未找到 | 可用 |
| 56 | `mistralai/Mistral-Large-3-675B-Instruct-2512` | Mistral | 非正式 | Apache-2.0 | 是（gated=false；consolidated 格式） | 675B 总 | 41B 激活 / 675B 总（模型卡） | 681.5 | 未取得 | 未标注 | 五个目录均未找到 | 可用 |
| 57 | `nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16` | NVIDIA Nemotron | 非正式 | OpenMDW-1.1 | 是（HF 元数据 gated=false） | 31.6B（HF 记录） | 3B 激活 / 30B 总（模型卡） | 65.8 | 262,144（config） | 文本 | OpenRouter: nvidia/nemotron-3.5-lightning；NanoGPT: nvidia/nemotron-3.5-lightning | 可用 |
| 58 | `nvidia/NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-BF16` | NVIDIA Nemotron | 非正式 | OpenMDW-1.1 | 是（HF 元数据 gated=false） | 124.5B（HF 记录） | 12B 激活 / 120B 总（模型卡） | 248.9 | 1,048,576（config） | 文本+图像 | OpenRouter: nvidia/nemotron-3.5-super-vl；NanoGPT: nvidia/nemotron-3.5-super-vl | 可用 |
| 59 | `nvidia/NVIDIA-Nemotron-3-Super-120B-A12B-BF16` | NVIDIA Nemotron | 非正式 | NVIDIA Nemotron Open Model License | 是（gated=false） | 123.6B（HF 记录） | 12B 激活 / 120B 总（模型卡） | 247.2 | 262,144（config） | 文本 | Featherless: nvidia/NVIDIA-Nemotron-3-Super-120B-A12B-BF16；OpenRouter: nvidia/nemotron-3-super-120b-a12b；NanoGPT: nvidia/nemotron-3-super-120b-a12b | 有条件可用 |
| 60 | `nvidia/NVIDIA-Nemotron-3-Ultra-550B-A55B-BF16` | NVIDIA Nemotron | 非正式 | OpenMDW-1.1 | 是（HF 元数据 gated=false） | 560.5B（HF 记录） | 55B 激活 / 550B 总（模型卡） | 1121.1 | 262,144（config） | 文本 | OpenRouter: nvidia/nemotron-3-ultra-550b-a55b；NanoGPT: nvidia/nemotron-3-ultra-550b-a55b | 可用 |
| 61 | `nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-BF16` | NVIDIA Nemotron | 非正式 | OpenMDW-1.1 | 是（HF 元数据 gated=false） | 74.9B（HF 记录） | 名称标 A9B | 149.8 | 262,144（config） | 文本+图像 | 五个目录均未找到 | 可用 |
| 62 | `nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-BF16` | NVIDIA Nemotron | 非正式 | OpenMDW-1.1 | 是（HF 元数据 gated=false） | 8.0B（HF 记录） | 名称 E4B | 16.0 | 65,536（config） | 文本 | Featherless: nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-BF16 | 可用 |
| 63 | `nvidia/NVIDIA-Nemotron-3.5-Bolt-E2B-BF16` | NVIDIA Nemotron | 非正式 | OpenMDW-1.1 | 是（HF 元数据 gated=false） | 5.1B（HF 记录） | 名称 E2B | 10.2 | 131,072（config） | 文本 | Featherless: nvidia/NVIDIA-Nemotron-3.5-Bolt-E2B-BF16 | 可用 |
| 64 | `nvidia/NVIDIA-Nemotron-Labs-Dory2.0-4B-BF16` | NVIDIA Nemotron | 非正式 | OpenMDW-1.1 | 是（HF 元数据 gated=false） | 4.1B（HF 记录） | 约 4B | 8.2 | 262,144（config） | 文本 | 五个目录均未找到 | 可用 |
| 65 | `nvidia/Nemotron-Labs-Sigma-8B-instruct` | NVIDIA Nemotron | 非正式 | NVIDIA Nemotron Open Model License | 是（gated=false） | 8.5B（HF 记录） | 约 8B | 17.0 | 8,192（config） | 文本 | 五个目录均未找到 | 有条件可用 |
| 66 | `meta-models/Muse-Glimmer-1.5-30B` | Meta Muse | 非正式 | Apache-2.0（HF 元数据） | 否：权重文件 HEAD 返回 403，页面提示本地区不可用 | 29.8B（HF 记录） | 约 29.8B | 59.6 | 1048576（OpenRouter 标注） | 文本+图像 | Featherless: meta-models/Muse-Glimmer-1.5-30B；OpenRouter: meta/muse-glimmer-1.5；NanoGPT: meta/muse-glimmer-1.5 | 有条件可用 |
| 67 | `meta-models/Muse-Glimmer-30B` | Meta Muse | 非正式 | Apache-2.0（HF 元数据） | 否：权重文件 HEAD 返回 403 | 29.8B（HF 记录） | 约 29.8B | 59.6 | 未取得 | 文本+图像 | OpenRouter: meta/muse-glimmer-30b；NanoGPT: meta/muse-glimmer-30b；Featherless: meta-models/Muse-Glimmer-30B | 有条件可用 |
| 68 | `meta-models/Muse-Spark-Open-816B-A42B` | Meta Muse | 非正式 | Muse Model License（自定义） | 否：gated=manual，权重 HEAD 403 | 822.0B（HF 记录） | 名称标 A42B | 1644.3 | 未取得 | 文本+图像 | OpenRouter: meta/muse-spark-open；NanoGPT: meta/muse-spark-open | 不可用 |
| 69 | `meta-llama/Llama-4-Maverick-17B-128E-Instruct` | Meta Llama | 非正式 | Llama 4 Community License | 否：gated=manual，本次 401 | 401.6B（HF 记录） | 名称 17B-128E | 803.2 | 未取得 | 文本+图像 | 五个目录均未找到 | 有条件可用 |
| 70 | `meta-llama/Llama-4-Scout-17B-16E-Instruct` | Meta Llama | 非正式 | Llama 4 Community License | 否：gated=manual，本次 401 | 108.6B（HF 记录） | 名称 17B-16E | 217.3 | 未取得 | 文本+图像 | 五个目录均未找到 | 有条件可用 |
| 71 | `meta-llama/Llama-3.3-70B-Instruct` | Meta Llama | 非正式 | Llama 3.3 Community License | 否：gated=manual，本次 401 | 70.6B（HF 记录） | 稠密，约 70B | 141.1 | 未取得 | 文本 | OpenRouter: meta-llama/llama-3.3-70b-instruct；NanoGPT: meta-llama/llama-3.3-70b-instruct；Featherless: meta-llama/Llama-3.3-70B-Instruct | 有条件可用 |
| 72 | `inclusionAI/Ling-3.2-air` | inclusionAI Ling | 非正式 | MIT | 是（HF 元数据 gated=false） | 127.9B（HF 记录） | 未稳定提取 | 129.3 | 1,048,576（config） | 未标注 | OpenRouter: inclusionai/ling-3.2-air；NanoGPT: inclusionai/ling-3.2-air；Featherless: inclusionAI/Ling-3.2-air | 可用 |
| 73 | `inclusionAI/Ling-3.3-flash` | inclusionAI Ling | 非正式 | MIT | 是（HF 元数据 gated=false） | 564.5B（HF 记录） | 25B 激活 / 560B 总（模型卡） | 566.7 | 1,048,576（config） | 文本+图像 | NanoGPT: inclusionai/ling-3.3-flash；PPIO: inclusionai/ling-3.3-flash | 可用 |
| 74 | `inclusionAI/Ling-3.2-flash` | inclusionAI Ling | 非正式 | MIT | 是（HF 元数据 gated=false） | 572.6B（HF 记录） | 未稳定提取 | 574.7 | 262,144（config） | 未标注 | OpenRouter: inclusionai/ling-3.2-flash；NanoGPT: inclusionai/ling-3.2-flash | 可用 |
| 75 | `inclusionAI/Ling-3.1-flash` | inclusionAI Ling | 非正式 | MIT | 是（HF 元数据 gated=false） | 572.1B（HF 记录） | 25B 激活（模型卡） | 573.8 | 262,144（config） | 文本 | OpenRouter: inclusionai/ling-3.1-flash；NanoGPT: inclusionai/ling-3.1-flash；PPIO: inclusionai/ling-3.1-flash | 可用 |
| 76 | `XiaomiMiMo/MiMo-V2.6-Flash-RL` | Xiaomi MiMo | 非正式 | MIT | 是（HF 元数据 gated=false） | 310.8B（HF 记录） | 15B 激活 / 309B 总（模型卡） | 172.9 | 1,048,576（config） | 文本 | Featherless: XiaomiMiMo/MiMo-V2.6-Flash-RL；OpenRouter: xiaomi/mimo-v2.6-flash（对应关系未核实）；NanoGPT: xiaomi/mimo-v2.6-flash（对应关系未核实）；PPIO: xiaomimimo/mimo-v2.6-flash（对应关系未核实） | 可用 |
| 77 | `XiaomiMiMo/MiMo-V2.6-Flash-MOPD` | Xiaomi MiMo | 非正式 | MIT | 是（HF 元数据 gated=false） | 310.8B（HF 记录） | 15B 激活 / 309B 总（模型卡） | 172.9 | 1,048,576（config） | 文本 | OpenRouter: xiaomi/mimo-v2.6-flash-mopd；Featherless: XiaomiMiMo/MiMo-V2.6-Flash-MOPD | 可用 |
| 78 | `XiaomiMiMo/MiMo-V2.6-Pro-RL` | Xiaomi MiMo | 非正式 | MIT | 是（HF 元数据 gated=false） | 1024.2B（HF 记录） | 42B 激活 / 1.02T 总（模型卡） | 566.0 | 1,048,576（config） | 文本 | OpenRouter: xiaomi/mimo-v2.6-pro（对应关系未核实）；NanoGPT: xiaomi/mimo-v2.6-pro（对应关系未核实）；PPIO: xiaomimimo/mimo-v2.6-pro（对应关系未核实） | 可用 |
| 79 | `XiaomiMiMo/MiMo-V2.5-Pro` | Xiaomi MiMo | 非正式 | MIT | 是（HF 元数据 gated=false） | 1023.2B（HF 记录） | 42B 激活 / 1.02T 总（模型卡） | 1033.4 | 1,048,576（config） | 文本 | 五个目录均未找到 | 可用 |
| 80 | `tencent/Hy4.1-flash` | 腾讯混元 | 非正式 | Tencent Hy License 1.0 | 是（gated=false） | 220.3B（HF 记录） | 未稳定提取 | 440.5 | 1,048,576（config） | 文本+图像 | OpenRouter: tencent/hy4.1-flash；NanoGPT: tencent/hy4.1-flash, TEE/hy4.1-flash；SiliconFlow: tencent/Hy4.1-flash；Featherless: tencent/Hy4.1-flash | 有条件可用 |
| 81 | `tencent/Hy4-flash` | 腾讯混元 | 非正式 | Tencent Hy License 1.0 | 是（gated=false） | 220.3B（HF 记录） | 未稳定提取 | 440.5 | 1,048,576（config） | 文本+图像 | OpenRouter: tencent/hy4-flash；NanoGPT: tencent/hy4-flash；PPIO: tencent/hy4-flash；Featherless: tencent/Hy4-flash | 有条件可用 |
| 82 | `tencent/Hy4` | 腾讯混元 | 非正式 | Tencent Hy License 1.0 | 是（gated=false） | 774.4B（HF 记录） | 未稳定提取 | 1548.9 | 1,048,576（config） | 文本+图像 | OpenRouter: tencent/hy4；NanoGPT: tencent/hy4；PPIO: tencent/hy4；Featherless: tencent/Hy4 | 有条件可用 |
| 83 | `stepfun-ai/Step-5-Preview` | 阶跃星辰 Step | 非正式 | StepFun Model License 1.0 | 是（gated=false） | 604.3B（HF 记录） | 27B 激活 / 600B 总（模型卡） | 650.3 | 1,048,576（config） | 未标注 | NanoGPT: stepfun/step-5-preview；PPIO: stepfun/step-5-preview | 有条件可用 |
| 84 | `stepfun-ai/Step-3.7-Flash` | 阶跃星辰 Step | 非正式 | Apache-2.0 | 是（HF 元数据 gated=false） | 201.4B（HF 记录） | 未稳定提取 | 402.7 | 262,144（config） | 文本+图像 | OpenRouter: stepfun/step-3.7-flash | 可用 |
| 85 | `baidu/ERNIE-5.5-Flash-Preview` | 百度 ERNIE | 非正式 | Apache-2.0 | 是（HF 元数据 gated=false） | 299.6B（HF 记录） | 14B 激活 / 280B 总（模型卡） | 165.9 | 1,048,576（config） | 文本 | OpenRouter: baidu/ernie-5.5-flash-preview；NanoGPT: baidu/ernie-5.5-flash-preview | 可用 |
| 86 | `LiquidAI/LFM2.5-24B-A2B` | Liquid AI | 非正式 | LFM Open License v1.0 | 是（gated=false） | 24.0B（HF 记录） | 2.45B 激活（模型卡） | 47.9 | 131,072（config） | 文本 | OpenRouter: liquid/lfm-2.5-24b-a2b；NanoGPT: liquid/lfm-2.5-24b-a2b | 有条件可用 |
| 87 | `LiquidAI/LFM3-1.7B` | Liquid AI | 非正式 | LFM Open License v1.0 | 是（gated=false） | 1.7B（HF 记录） | 稠密，约 1.7B | 3.5 | 262,144（config） | 文本 | OpenRouter: liquid/lfm-3-1.7b | 有条件可用 |
| 88 | `ibm-granite/granite-4.2-30b` | IBM Granite | 非正式 | Apache-2.0 | 是（HF 元数据 gated=false） | 29.3B（HF 记录） | 稠密，约 29.3B | 58.6 | 131,072（config） | 文本 | 五个目录均未找到 | 可用 |
| 89 | `ibm-granite/granite-4.2-8b` | IBM Granite | 非正式 | Apache-2.0 | 是（HF 元数据 gated=false） | 8.8B（HF 记录） | 稠密，约 8.8B | 17.6 | 131,072（config） | 文本 | OpenRouter: ibm-granite/granite-4.2-8b；NanoGPT: ibm-granite/granite-4.2-8b | 可用 |
| 90 | `allenai/Olmo-Research-Preview-72B-A4B-Base` | Allen AI Olmo | 非正式 | Olmo Research Preview 条款 | 否：gated=manual，需申请，本次 401 | 72.6B（HF 记录） | 名称标 A4B | 145.2 | 未取得 | 文本 | 五个目录均未找到 | 不可用 |
| 91 | `ServiceNow-AI/Apriel-Agent-26B-A4B-Preview` | ServiceNow Apriel | 非正式 | MIT | 是（HF 元数据 gated=false） | 25.8B（HF 记录） | 名称标 A4B | 51.6 | 262,144（config） | 文本+图像 | Featherless: ServiceNow-AI/Apriel-Agent-26B-A4B-Preview | 可用 |
| 92 | `LGAI-EXAONE/K-EXAONE-2.0-750B-A37B` | LG EXAONE | 非正式 | Apache-2.0 | 是（HF 元数据 gated=false） | 749.4B（HF 记录） | 名称标 A37B | 1498.7 | 262,144（config） | 文本 | 五个目录均未找到 | 可用 |
| 93 | `internlm/Sage-S2.1` | 上海 AI Lab | 非正式 | MIT（模型卡声明） | 是（gated=false） | 753.3B（HF 记录） | 未稳定提取 | 1506.7 | 1,048,576（config） | 未标注 | 五个目录均未找到 | 可用 |
| 94 | `CohereLabs/command-a-plus-05-2026-bf16` | Cohere | 非正式 | Apache-2.0 | 是（HF 元数据 gated=false） | 218.8B（HF 记录） | 25B 激活 / 218B 总（模型卡） | 437.5 | 200,000（config） | 文本+图像 | OpenRouter: cohere/command-a-plus | 可用 |
| 95 | `CohereLabs/North-Mini-Code-1.0` | Cohere | 非正式 | Apache-2.0 | 是（HF 元数据 gated=false） | 30.5B（HF 记录） | 未稳定提取 | 61.0 | 500,000（config） | 文本 | 五个目录均未找到 | 可用 |
| 96 | `ByteDance-Seed/Seed-OSS-36B-Instruct` | 字节 Seed | 非正式 | Apache-2.0 | 是（HF 元数据 gated=false） | 36.2B（HF 记录） | 稠密，约 36B | 72.3 | 524,288（config） | 文本 | SiliconFlow: ByteDance-Seed/Seed-OSS-36B-Instruct | 可用 |
| 97 | `meituan-longcat/LongCat-2.5` | 美团 LongCat | 非正式 | MIT | 是（HF 元数据 gated=false） | 1779.8B（HF 记录） | 未稳定提取 | 3562.0 | 524,288（config） | 文本+图像 | NanoGPT: meituan/longcat-2.5 | 可用 |
| 98 | `meituan-longcat/LongCat-2.0` | 美团 LongCat | 非正式 | MIT | 是（HF 元数据 gated=false） | 1775.6B（HF 记录） | 未稳定提取 | 3551.7 | 262,144（config） | 文本 | NanoGPT: longcat-2.0；SiliconFlow: meituan-longcat/LongCat-2.0 | 可用 |
| 99 | `thinkingmachines/Inkling-2-Mini` | Thinking Machines | 非正式 | Apache-2.0 | 是（HF 元数据 gated=false） | 26.4B（HF 记录） | 未公布（HF 记录参数约 26.4B） | 20.2 | 1,048,576（config） | 文本+图像 | OpenRouter: thinkingmachines/inkling-2-mini；NanoGPT: thinkingmachines/inkling-2-mini | 可用 |
| 100 | `thinkingmachines/Inkling-2-Small` | Thinking Machines | 非正式 | Apache-2.0 | 是（HF 元数据 gated=false） | 594.1B（HF 记录） | 未稳定提取 | 393.5 | 1,048,576（config） | 文本+图像 | OpenRouter: thinkingmachines/inkling-2-small；NanoGPT: thinkingmachines/inkling-2-small | 可用 |
| 101 | `thinkingmachines/Inkling` | Thinking Machines | 非正式 | Apache-2.0 | 是（HF 元数据 gated=false） | 952.4B（HF 记录） | 未稳定提取 | 1904.8 | 未取得 | 文本+图像 | OpenRouter: thinkingmachines/inkling；NanoGPT: thinkingmachines/inkling | 可用 |

## 6. 许可、人民币路径、Genesis 相关性与判定理由

| model_id | 商用 / 微调 / 再分发限制 | 人民币友好托管 | Genesis 相关性 | 判定与理由 | 后续对照 |
| --- | --- | --- | --- | --- | --- |
| `google/gemma-4-12B-it` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | 未在上述人民币友好目录中找到 | 正式候选 A。 | **可用**：Apache-2.0，权重可下载；在线目录只在 NanoGPT 找到，NanoGPT 未列支付宝。 备注：base 版 google/gemma-4-12B 同许可、同体积。 | — |
| `nvidia/Nemotron-Labs-Cascade-3-30B-A3B` | OpenMDW-1.1：允许商用、修改、再分发；分发须保留协议与来源通知；不对输出另加限制；主动提起专利诉讼可致授权终止。 | Featherless（账单说明列支付宝/微信） | 正式候选 B。 | **可用**：OpenMDW-1.1，权重可下载；Featherless 目录列出，但此前实际调用返回 model_not_deployed，在线可调用性未确认。 | — |
| `openai/gpt-oss-120b` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | 正式候选 C。 | **可用**：Apache-2.0，权重可下载；OpenRouter、NanoGPT、Featherless 目录列出。 备注：权重大小取仓库根目录 MXFP4 文件合计 65.2 GB；仓库另有 original/ 与 metal/ 副本，未重复计入。 | — |
| `Qwen/Qwen4-35B-A3B` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | 正式候选 D。 | **可用**：Apache-2.0，权重可下载；OpenRouter、NanoGPT、PPIO、Featherless 目录列出。 | — |
| `google/gemma-4-E2B-it` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | Featherless（账单说明列支付宝/微信） | 正式候选 E，低成本对照。 | **可用**：Apache-2.0，权重可下载；只在 Featherless 目录找到。 备注：HF 记录参数量约 5.12B，含嵌入参数。 | — |
| `google/gemma-4-31B-it` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | 与 A 同代更大稠密版，可作同系列能力上限对照。 | **可用**：Apache-2.0，权重可下载；OpenRouter（含 :free 条目）、NanoGPT、Featherless 目录列出。 备注：未确认 :free 条目对本账户是否免费。 | 值得后续对照 |
| `google/gemma-4-26B-A4B-it` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | Gemma 4 的 MoE 版，和 D 一样是低激活参数路线。 | **可用**：Apache-2.0，权重可下载；OpenRouter（含 :free 条目）、NanoGPT、Featherless 目录列出。 备注：ServiceNow Apriel-Agent-26B-A4B-Preview 基于它。 | 值得后续对照 |
| `google/gemma-4-E4B-it` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | Featherless（账单说明列支付宝/微信） | 比 E 稍大的低成本型号。 | **可用**：Apache-2.0，权重可下载；Featherless 目录列出。 | 可选低成本对照 |
| `google/gemma-4-12B` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | 未在上述人民币友好目录中找到 | 正式候选 A 的 base 版，用于后训练对照。 | **可用**：Apache-2.0，权重可下载；本次五个目录都未按此 id 找到。 | — |
| `google/gemma-4-E2B` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | Featherless（账单说明列支付宝/微信） | E 的 base 版，后训练对照用。 | **可用**：Apache-2.0，权重可下载；Featherless 目录列出。 | — |
| `openai/gpt-oss-20b` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | C 的小尺寸同系列，低成本备用参考。 | **可用**：Apache-2.0，权重可下载，约 13.8 GB；OpenRouter、NanoGPT、Featherless 目录列出。 备注：权重大小取根目录文件合计。 | 可选低成本对照 |
| `Qwen/Qwen3.8-27B` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝）；硅基流动中国站（人民币标价） | 此前留作后续补充；在线入口最多的非正式 Qwen。 | **可用**：Apache-2.0，权重可下载；OpenRouter、NanoGPT、PPIO、硅基流动、Featherless 五个目录都列出。 备注：config 的 max_position_embeddings 为 262144；模型卡另提到可扩展到约 1M，扩展后的效果尚未验证。 | 最值得后续对照 |
| `Qwen/Qwen3.6-27B` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝）；硅基流动中国站（人民币标价） | Qwen3.8-27B 的上一代，同体积。 | **可用**：Apache-2.0，权重可下载；五个目录都列出。 | 低优先（已被 3.8 取代） |
| `Qwen/Qwen3.6-35B-A3B` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝）；硅基流动中国站（人民币标价） | D 之前的 35B-A3B MoE。 | **可用**：Apache-2.0，权重可下载；五个目录都列出。 | 低优先 |
| `Qwen/Qwen3.5-27B` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝）；硅基流动中国站（人民币标价） | 更早一代 27B。 | **可用**：Apache-2.0，权重可下载；五个目录都列出。 | 低优先 |
| `Qwen/Qwen3.5-35B-A3B` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | PPIO（支付宝）；OpenRouter（满足账单国家条件时有支付宝）；硅基流动中国站（人民币标价） | 更早一代 MoE。 | **可用**：Apache-2.0，权重可下载；OpenRouter、NanoGPT、PPIO、硅基流动列出。 | 低优先 |
| `Qwen/Qwen3.5-9B` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝）；硅基流动中国站（人民币标价） | 小模型，低成本参考。 | **可用**：Apache-2.0，权重可下载，约 19.3 GB；OpenRouter、NanoGPT、硅基流动、Featherless 列出。 | 可选低成本对照 |
| `Qwen/Qwen3.5-122B-A10B` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | PPIO（支付宝）；OpenRouter（满足账单国家条件时有支付宝） | 中大型 MoE，自托管成本高。 | **可用**：Apache-2.0，权重可下载；OpenRouter、NanoGPT、PPIO 列出。 | 低优先 |
| `Qwen/Qwen3.5-397B-A17B` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | 大型 MoE，只适合在线对照或教师参考。 | **可用**：Apache-2.0 且权重可下载，但约 806.8 GB；OpenRouter、NanoGPT、PPIO 列出，可在线对照。 | 低优先（体积） |
| `Qwen/Qwen3-Coder-Next` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | 偏编程与 Agent 的专用模型。 | **可用**：Apache-2.0，权重可下载；OpenRouter、NanoGPT、Featherless 列出。 | 可选编程对照 |
| `Qwen/Qwen-AgentWorld-35B-A3B` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | Featherless（账单说明列支付宝/微信） | 模型卡称其为用于智能体环境模拟的语言世界模型，不是通用核心模型。 | **可用**：Apache-2.0，权重可下载；Featherless 列出。 | 不建议作 Core |
| `Qwen/Qwen3.8-2.4T-A95B` | 允许使用、修改、微调；MaaS 或 AI 工作助手业务且连续 12 个月收入超过 5000 万美元时，商用前须另获 Qwen 许可；月活超 1 亿或月收入超 2000 万美元须显著展示模型名。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | 旗舰级开放权重，只适合在线参考。 | **有条件可用**：自定义许可带 MaaS/AI 工作助手收入门槛；权重约 4892 GB。OpenRouter、PPIO、Featherless 列出。 | 不建议 |
| `Qwen/Qwen3.8-Flash-Next` | 允许使用、修改、微调；但只要经营 MaaS 或 AI 工作助手业务，商用前须另获 Qwen 许可，没有收入门槛豁免。 | Featherless（账单说明列支付宝/微信） | 许可风险高于 Apache 的 Qwen。 | **有条件可用**：自定义许可对 MaaS/AI 工作助手业务要求另获许可；Genesis 若做成面向用户的工作助手，可能落入该定义。Featherless 列出。 | 不建议 |
| `deepseek-ai/DeepSeek-V4.1-Flash-1214` | MIT：允许商用、修改、再分发；须保留版权与许可声明。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | 最新 DeepSeek Flash，适合在线对照。 | **可用**：MIT，权重可下载；OpenRouter、NanoGPT、PPIO、Featherless 列出。此前因约 510 GB 体积被排除出正式席，在线调用不受体积限制。 | 值得后续对照（在线） |
| `deepseek-ai/DeepSeek-V4.1-Flash-1017` | MIT：允许商用、修改、再分发；须保留版权与许可声明。 | Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | V4.1-Flash 的中间版本。 | **可用**：MIT，权重可下载；OpenRouter、NanoGPT、Featherless 列出。 | 低优先 |
| `deepseek-ai/DeepSeek-V4.1-Flash` | MIT：允许商用、修改、再分发；须保留版权与许可声明。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝）；硅基流动中国站（人民币标价） | V4.1-Flash 首发版。 | **可用**：MIT，权重可下载；OpenRouter、NanoGPT、PPIO、硅基流动、Featherless 列出。 | 低优先 |
| `deepseek-ai/DeepSeek-V4-Flash-0731` | MIT：允许商用、修改、再分发；须保留版权与许可声明。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | 上一代 Flash。 | **可用**：MIT，权重可下载；OpenRouter、NanoGPT、PPIO、Featherless 列出。 | 低优先 |
| `deepseek-ai/DeepSeek-V4-Flash` | MIT：允许商用、修改、再分发；须保留版权与许可声明。 | Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝）；硅基流动中国站（人民币标价） | 上一代 Flash 首发。 | **可用**：MIT，权重可下载；多个目录列出。 | 低优先 |
| `deepseek-ai/DeepSeek-V4-Pro-0813` | MIT：允许商用、修改、再分发；须保留版权与许可声明。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | 大型模型，只适合在线对照。 | **可用**：MIT，权重可下载，但约 892.7 GB；OpenRouter、NanoGPT、PPIO、Featherless 列出。 | 低优先（体积） |
| `deepseek-ai/DeepSeek-V4-Pro` | MIT：允许商用、修改、再分发；须保留版权与许可声明。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝）；硅基流动中国站（人民币标价） | 大型模型。 | **可用**：MIT，权重可下载，约 864.7 GB；多个目录列出。 | 低优先（体积） |
| `deepseek-ai/DeepSeek-V3.2` | MIT：允许商用、修改、再分发；须保留版权与许可声明。 | Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝）；硅基流动中国站（人民币标价） | 更早一代。 | **可用**：MIT，权重可下载；多个目录列出。 | 低优先 |
| `zai-org/GLM-5.3-Flash` | MIT：允许商用、修改、再分发；须保留版权与许可声明。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝）；硅基流动中国站（人民币标价） | MIT 的 GLM Flash。 | **可用**：MIT，权重可下载；OpenRouter、NanoGPT、PPIO、硅基流动、Featherless 列出。此前因约 328 GB 体积未进正式席，在线可对照。 | 值得后续对照（在线） |
| `zai-org/GLM-5.4` | 允许使用、修改、微调、再分发；若经营 MaaS 且连续 12 个月收入超过 10 亿美元，商用前须通过 Z.AI 安全审查。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | 最新 GLM，门槛对小规模使用通常不触发，但仍是自定义条款。 | **有条件可用**：自定义许可带 MaaS 收入门槛；约 780 GB。OpenRouter、NanoGPT、PPIO、Featherless 列出。 | 可选在线参考 |
| `zai-org/GLM-5.3` | 允许使用、修改、微调、再分发；若经营 MaaS 且连续 12 个月收入超过 100 亿美元，商用前须通过 Z.AI 安全审查。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝）；硅基流动中国站（人民币标价） | 注意：GLM-5.3 本体是自定义许可，MIT 的是 GLM-5.3-Flash。 | **有条件可用**：自定义许可带 MaaS 收入门槛；约 755.6 GB。多个目录列出。 | 低优先 |
| `zai-org/GLM-5.2` | MIT：允许商用、修改、再分发；须保留版权与许可声明。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝）；硅基流动中国站（人民币标价） | 大型 MIT 模型。 | **可用**：MIT，权重可下载，约 1506.7 GB；多个目录列出。 | 低优先（体积） |
| `zai-org/GLM-5.1` | MIT：允许商用、修改、再分发；须保留版权与许可声明。 | PPIO（支付宝）；OpenRouter（满足账单国家条件时有支付宝） | 更早一代。 | **可用**：MIT，权重可下载，约 1507.7 GB；OpenRouter、NanoGPT、PPIO 列出。 | 低优先 |
| `zai-org/GLM-5` | MIT：允许商用、修改、再分发；须保留版权与许可声明。 | PPIO（支付宝）；OpenRouter（满足账单国家条件时有支付宝） | 更早一代。 | **可用**：MIT，权重可下载，约 1507.7 GB；OpenRouter、NanoGPT、PPIO 列出。 | 低优先 |
| `zai-org/GLM-4.7-Flash` | MIT：允许商用、修改、再分发；须保留版权与许可声明。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | 体积适中的 MIT GLM。 | **可用**：MIT，权重可下载，约 62.4 GB；OpenRouter、NanoGPT、PPIO、Featherless 列出。 | 可选对照 |
| `MiniMaxAI/MiniMax-M3.1-Flash` | MiniMax Community License：非商业用途按 MIT 式授权；商业用途须显著展示 “Built with MiniMax …”，并至少一次性通知 MiniMax；年收入超过 2000 万美元须事先书面授权。附禁止用途清单。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | 此前因商业条款未进正式席。 | **有条件可用**：商业使用附署名、通知或授权条件；约 250 GB。OpenRouter、NanoGPT、PPIO、Featherless 列出。 | 不建议 |
| `MiniMaxAI/MiniMax-M3` | MiniMax Community License：非商业用途按 MIT 式授权；商业用途须显著展示 “Built with MiniMax …”，并至少一次性通知 MiniMax；年收入超过 2000 万美元须事先书面授权。附禁止用途清单。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | 同上。 | **有条件可用**：商业使用附署名、通知或授权条件；约 854 GB。多个目录列出。 | 不建议 |
| `MiniMaxAI/MiniMax-M2.7` | 非商业用途允许；任何商业用途须事先取得 MiniMax 书面授权。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | 托管目录虽列出，但自托管商用受限。 | **不可用**：许可证禁止未经书面授权的商业使用，不符合 Genesis 商业化要求。 | 不建议 |
| `MiniMaxAI/MiniMax-M2.5` | 授予使用、修改、衍生和分发权利；分发时须附协议并保留 Notice 声明；附禁止用途清单（含军事用途等）。未见收入门槛。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | 比 M2.7 宽松。 | **有条件可用**：自定义许可，商业使用未见收入门槛，但有禁止用途清单和声明要求；约 230 GB。 | 低优先 |
| `moonshotai/Kimi-K3.1-Pro` | 自定义许可：允许使用、修改、微调；经营 MaaS 且连续 12 个月收入超过 2000 万美元须与月之暗面另签协议；月活超 1 亿或月收入超 2000 万美元须显著展示模型名。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | 此前因许可门槛未进正式席。 | **有条件可用**：自定义许可带 MaaS/收入门槛；约 1561 GB。OpenRouter、NanoGPT、PPIO、Featherless 列出。 | 可选在线参考 |
| `moonshotai/Kimi-K3` | 自定义许可：允许使用、修改、微调；经营 MaaS 且连续 12 个月收入超过 2000 万美元须与月之暗面另签协议；月活超 1 亿或月收入超 2000 万美元须显著展示模型名。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | 同上。 | **有条件可用**：与 K3.1-Pro 同类门槛；约 1561 GB。多个目录列出。 | 不建议 |
| `moonshotai/Kimi-K2.7-Code` | Modified MIT：MIT 式授权，另加月活超 1 亿或月收入超 2000 万美元时须在界面显著展示模型名。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝）；硅基流动中国站（人民币标价） | 偏编程。 | **有条件可用**：许可基本宽松，仅大规模时有署名要求；约 595 GB。多个目录列出，含硅基流动。 | 低优先（体积） |
| `moonshotai/Kimi-K2.6` | Modified MIT：MIT 式授权，另加月活超 1 亿或月收入超 2000 万美元时须在界面显著展示模型名。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝）；硅基流动中国站（人民币标价） | 更早一代。 | **有条件可用**：同上；约 595 GB。 | 低优先 |
| `moonshotai/Kimi-K2.5` | Modified MIT：MIT 式授权，另加月活超 1 亿或月收入超 2000 万美元时须在界面显著展示模型名。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | 更早一代。 | **有条件可用**：同上；约 595 GB。 | 低优先 |
| `moonshotai/Kimi-Linear-48B-A3B-Instruct` | MIT：允许商用、修改、再分发；须保留版权与许可声明。 | 未在上述人民币友好目录中找到 | 线性注意力混合结构，较旧。 | **可用**：MIT，权重可下载，约 98.2 GB；本次五个目录都未找到。 | 低优先 |
| `mistralai/NemoChonk-Nano-95B-A7B-Preview` | Mistral 5 Ecosystem Open-Weight License：若经营 MaaS，或连续 12 个月收入超过 10 亿美元，须与 Mistral 另签商业许可；内部使用例外仅限临时测试、评估。 | OpenRouter（满足账单国家条件时有支付宝） | 此前因 Preview、许可和格式未进正式席。 | **有条件可用**：Preview；自定义许可；非标准 consolidated 格式。OpenRouter/NanoGPT 以 mistralai/mistral-5-nano 名义列出（OpenRouter 标注对应此 HF 仓库）。 | 不建议 |
| `mistralai/NemoChonk-Flash-422B-A24B-Preview` | Mistral 5 Ecosystem Open-Weight License：若经营 MaaS，或连续 12 个月收入超过 10 亿美元，须与 Mistral 另签商业许可；内部使用例外仅限临时测试、评估。 | OpenRouter（满足账单国家条件时有支付宝） | 同上。 | **有条件可用**：Preview；自定义许可；consolidated 格式。OpenRouter/NanoGPT 以 mistralai/mistral-5-flash 名义列出。 | 不建议 |
| `mistralai/Mistral-Large-4-1T-A52B` | 若经营 MaaS 业务，商业使用前须与 Mistral 另签商业许可；内部使用例外。 | OpenRouter（满足账单国家条件时有支付宝） | 大型。 | **有条件可用**：自定义许可带 MaaS 条件；约 1061 GB。OpenRouter/NanoGPT 以 mistral-large-4 名义列出。 | 不建议 |
| `mistralai/Mistral-Medium-3.5-128B` | 公司全球合并月收入超过 2000 万美元时无权使用，须另购商业许可。 | Featherless（账单说明列支付宝/微信） | 中型。 | **有条件可用**：自定义许可带收入上限；Featherless 列出。 | 低优先 |
| `mistralai/Devstral-2-123B-Instruct-2512` | 公司全球合并月收入超过 2000 万美元时无权使用，须另购商业许可。 | 未在上述人民币友好目录中找到 | 偏编程 Agent。 | **有条件可用**：自定义许可带收入上限；NanoGPT 列出。 | 低优先 |
| `mistralai/Mistral-Small-4-119B-2603` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | 未在上述人民币友好目录中找到 | Mistral 中少数 Apache 型号。 | **可用**：Apache-2.0，权重可下载；NanoGPT 列出。 | 可选对照 |
| `mistralai/Leanstral-1.5-119B-A6B` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | 未在上述人民币友好目录中找到 | 名称显示偏形式化证明/Lean，通用性未核实。 | **可用**：Apache-2.0，权重可下载；本次目录未找到。 | 低优先 |
| `mistralai/Mistral-Large-3-675B-Instruct-2512` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | 未在上述人民币友好目录中找到 | 大型 Apache 模型。 | **可用**：Apache-2.0，权重可下载，但约 681.5 GB；本次目录未按此 id 找到。 | 低优先（体积） |
| `nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16` | OpenMDW-1.1：允许商用、修改、再分发；分发须保留协议与来源通知；不对输出另加限制；主动提起专利诉讼可致授权终止。 | OpenRouter（满足账单国家条件时有支付宝） | 与 B 同为 30B-A3B 规模，可作 NVIDIA 同规模对照。 | **可用**：OpenMDW-1.1，权重可下载，约 65.8 GB；OpenRouter（含 :free 条目）、NanoGPT 以 nvidia/nemotron-3.5-lightning 列出。 备注：HF 上无 nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B 这个名字（401），官方仓库带 -BF16 后缀。 | 值得后续对照 |
| `nvidia/NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-BF16` | OpenMDW-1.1：允许商用、修改、再分发；分发须保留协议与来源通知；不对输出另加限制；主动提起专利诉讼可致授权终止。 | OpenRouter（满足账单国家条件时有支付宝） | 视觉语言版本。 | **可用**：OpenMDW-1.1，权重可下载，约 248.9 GB；OpenRouter、NanoGPT 以 nemotron-3.5-super-vl 列出。 | 低优先 |
| `nvidia/NVIDIA-Nemotron-3-Super-120B-A12B-BF16` | 本次未读取该许可原文；HF 标注为自定义许可。 | Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | 上一代 Super。 | **有条件可用**：自定义 NVIDIA 许可，原文未核对；Featherless 列出，OpenRouter、NanoGPT 以 nemotron-3-super-120b-a12b 列出。 | 低优先 |
| `nvidia/NVIDIA-Nemotron-3-Ultra-550B-A55B-BF16` | OpenMDW-1.1：允许商用、修改、再分发；分发须保留协议与来源通知；不对输出另加限制；主动提起专利诉讼可致授权终止。 | OpenRouter（满足账单国家条件时有支付宝） | 大型。 | **可用**：OpenMDW-1.1，权重可下载，但约 1121 GB；OpenRouter、NanoGPT 列出。 | 低优先（体积） |
| `nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-BF16` | OpenMDW-1.1：允许商用、修改、再分发；分发须保留协议与来源通知；不对输出另加限制；主动提起专利诉讼可致授权终止。 | 未在上述人民币友好目录中找到 | 模型卡称面向本地 Agent 任务的视觉语言模型，基于 Super-VL。 | **可用**：OpenMDW-1.1，权重可下载；本次目录未找到。 | 可选对照 |
| `nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-BF16` | OpenMDW-1.1：允许商用、修改、再分发；分发须保留协议与来源通知；不对输出另加限制；主动提起专利诉讼可致授权终止。 | Featherless（账单说明列支付宝/微信） | 小模型衍生。 | **可用**：OpenMDW-1.1，权重可下载；Featherless 列出。 | 低优先 |
| `nvidia/NVIDIA-Nemotron-3.5-Bolt-E2B-BF16` | OpenMDW-1.1：允许商用、修改、再分发；分发须保留协议与来源通知；不对输出另加限制；主动提起专利诉讼可致授权终止。 | Featherless（账单说明列支付宝/微信） | HF 标注 base_model 为 google/gemma-4-E2B-it，是 E 的 NVIDIA 后训练衍生版。 | **可用**：OpenMDW-1.1，权重可下载；Featherless 列出。 | 可选低成本对照 |
| `nvidia/NVIDIA-Nemotron-Labs-Dory2.0-4B-BF16` | OpenMDW-1.1：允许商用、修改、再分发；分发须保留协议与来源通知；不对输出另加限制；主动提起专利诉讼可致授权终止。 | 未在上述人民币友好目录中找到 | 模型卡写支持语言为 English，中文能力存疑；循环混合结构。 | **可用**：OpenMDW-1.1，权重可下载，约 8.2 GB；本次目录未找到。 | 不建议作 Core |
| `nvidia/Nemotron-Labs-Sigma-8B-instruct` | 本次未读取原文。 | 未在上述人民币友好目录中找到 | 不适合作为通用 Agent 核心的直接候选。 | **有条件可用**：连续扩散语言模型，研究和工程生态不同于自回归模型；上下文 8192；本次目录未找到。 | 不建议 |
| `meta-models/Muse-Glimmer-1.5-30B` | HF 元数据标 Apache-2.0；LICENSE 与 USAGE_POLICY 文件本次返回 403，原文未读到。 | Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | 此前因地区 403 未进正式席。 | **有条件可用**：许可标注 Apache-2.0，但本地区无法下载权重；OpenRouter、NanoGPT、Featherless 目录列出，可在线调用。 备注：在线调用不等于能自托管或后训练。 | 可选在线对照 |
| `meta-models/Muse-Glimmer-30B` | 同上，原文未读到。 | Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | 上一代 Glimmer。 | **有条件可用**：本地区无法下载权重；OpenRouter、NanoGPT、Featherless 列出。 | 低优先 |
| `meta-models/Muse-Spark-Open-816B-A42B` | 原文 403 未读到。 | OpenRouter（满足账单国家条件时有支付宝） | OpenRouter、NanoGPT 列出 muse-spark-open。 | **不可用**：需申请访问，且本地区 403，许可原文未读到；约 1644 GB。 | 不建议 |
| `meta-llama/Llama-4-Maverick-17B-128E-Instruct` | Llama 社区许可（HF 元数据）；原文需接受 gated 条款，本次 401 未读到。 | 未在上述人民币友好目录中找到 | 较旧。 | **有条件可用**：需申请访问；自定义社区许可未核对；本次目录未按此 id 找到。 | 不建议 |
| `meta-llama/Llama-4-Scout-17B-16E-Instruct` | Llama 社区许可（HF 元数据）；原文需接受 gated 条款，本次 401 未读到。 | 未在上述人民币友好目录中找到 | 较旧。 | **有条件可用**：需申请访问；自定义社区许可未核对。 | 不建议 |
| `meta-llama/Llama-3.3-70B-Instruct` | Llama 社区许可（HF 元数据）；原文需接受 gated 条款，本次 401 未读到。 | Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | 较旧。 | **有条件可用**：需申请访问；OpenRouter、NanoGPT、Featherless 列出。 | 不建议 |
| `inclusionAI/Ling-3.2-air` | MIT：允许商用、修改、再分发；须保留版权与许可声明。 | Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | 模型卡强调工作流自动化与专业文档推理。 | **可用**：MIT，权重可下载，约 129.3 GB；OpenRouter、NanoGPT、Featherless 列出。 | 值得后续对照 |
| `inclusionAI/Ling-3.3-flash` | MIT：允许商用、修改、再分发；须保留版权与许可声明。 | PPIO（支付宝） | 2026-12-24 发布的新模型。 | **可用**：MIT，权重可下载，但约 566.7 GB；NanoGPT、PPIO 列出。 | 可选在线对照 |
| `inclusionAI/Ling-3.2-flash` | MIT：允许商用、修改、再分发；须保留版权与许可声明。 | OpenRouter（满足账单国家条件时有支付宝） | 大型。 | **可用**：MIT，权重可下载，约 574.7 GB；OpenRouter、NanoGPT 列出。 | 低优先（体积） |
| `inclusionAI/Ling-3.1-flash` | MIT：允许商用、修改、再分发；须保留版权与许可声明。 | PPIO（支付宝）；OpenRouter（满足账单国家条件时有支付宝） | 大型。 | **可用**：MIT，权重可下载，约 573.8 GB；多个目录列出。 | 低优先（体积） |
| `XiaomiMiMo/MiMo-V2.6-Flash-RL` | MIT：允许商用、修改、再分发；须保留版权与许可声明。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | 效率平衡版。 | **可用**：MIT，权重可下载，约 172.9 GB；Featherless 列出此 RL 仓库。目录中的 mimo-v2.6-flash 是否就是 RL 或 MOPD 版本，未核实。 备注：不带后缀的 XiaomiMiMo/MiMo-V2.6-Flash 返回 401，不存在公开仓库。 | 可选在线对照 |
| `XiaomiMiMo/MiMo-V2.6-Flash-MOPD` | MIT：允许商用、修改、再分发；须保留版权与许可声明。 | Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | MOPD 版本。 | **可用**：MIT，权重可下载；OpenRouter 列出 mimo-v2.6-flash-mopd，Featherless 列出。 | 低优先 |
| `XiaomiMiMo/MiMo-V2.6-Pro-RL` | MIT：允许商用、修改、再分发；须保留版权与许可声明。 | PPIO（支付宝）；OpenRouter（满足账单国家条件时有支付宝） | 旗舰版。 | **可用**：MIT，权重可下载，但约 566 GB；目录中的 mimo-v2.6-pro 对应关系未核实。 | 低优先（体积） |
| `XiaomiMiMo/MiMo-V2.5-Pro` | MIT：允许商用、修改、再分发；须保留版权与许可声明。 | 未在上述人民币友好目录中找到 | 上一代。 | **可用**：MIT，权重可下载，约 1033 GB；本次目录未找到。 | 低优先 |
| `tencent/Hy4.1-flash` | Tencent Hy License 1.0：基于 Apache-2.0 修改；经营 MaaS 且连续 12 个月全球总收入超过 5000 万美元，或产品月活超过 1 亿时，须另获书面许可。 | Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝）；硅基流动中国站（人民币标价） | 2026-12-22 发布。 | **有条件可用**：自定义许可带 MaaS 收入/月活门槛；约 440.5 GB。OpenRouter、NanoGPT、硅基流动、Featherless 列出。 | 低优先 |
| `tencent/Hy4-flash` | Tencent Hy License 1.0：基于 Apache-2.0 修改；经营 MaaS 且连续 12 个月全球总收入超过 5000 万美元，或产品月活超过 1 亿时，须另获书面许可。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | 上一代 flash。 | **有条件可用**：同上；约 440.5 GB。 | 低优先 |
| `tencent/Hy4` | Tencent Hy License 1.0：基于 Apache-2.0 修改；经营 MaaS 且连续 12 个月全球总收入超过 5000 万美元，或产品月活超过 1 亿时，须另获书面许可。 | PPIO（支付宝）；Featherless（账单说明列支付宝/微信）；OpenRouter（满足账单国家条件时有支付宝） | 大型。 | **有条件可用**：同上；约 1549 GB。 | 不建议 |
| `stepfun-ai/Step-5-Preview` | 允许商用；经营 MaaS 且连续 12 个月收入超过 2000 万美元须另签商业许可；硬件厂商预装另有条件；大规模时有署名要求。 | PPIO（支付宝） | OpenRouter 标注的 stepfun-ai/Step-5 本次返回 401，未找到公开仓库。 | **有条件可用**：Preview，自定义许可；约 650 GB。NanoGPT、PPIO 以 step-5-preview 列出。 | 不建议 |
| `stepfun-ai/Step-3.7-Flash` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | OpenRouter（满足账单国家条件时有支付宝） | Apache 的 Step Flash。 | **可用**：Apache-2.0，权重可下载，约 402.7 GB；OpenRouter、NanoGPT 列出。 | 可选在线对照 |
| `baidu/ERNIE-5.5-Flash-Preview` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | OpenRouter（满足账单国家条件时有支付宝） | Preview；有 base 版。 | **可用**：Apache-2.0，权重可下载，约 165.9 GB；OpenRouter、NanoGPT 列出。 | 可选在线对照 |
| `LiquidAI/LFM2.5-24B-A2B` | LFM Open License v1.0：商业使用以年收入低于 1000 万美元为条件；超过门槛的商业使用不在授权范围内。 | OpenRouter（满足账单国家条件时有支付宝） | 面向端侧/快速 Agent。 | **有条件可用**：自定义许可带年收入门槛；OpenRouter、NanoGPT 列出。 | 低优先 |
| `LiquidAI/LFM3-1.7B` | LFM Open License v1.0：商业使用以年收入低于 1000 万美元为条件；超过门槛的商业使用不在授权范围内。 | OpenRouter（满足账单国家条件时有支付宝） | 小模型。 | **有条件可用**：自定义许可带年收入门槛；OpenRouter 列出。 | 不建议作 Core |
| `ibm-granite/granite-4.2-30b` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | 未在上述人民币友好目录中找到 | 企业向模型，中文能力未核实。 | **可用**：Apache-2.0，权重可下载，约 58.6 GB；本次目录未找到。 | 低优先 |
| `ibm-granite/granite-4.2-8b` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | OpenRouter（满足账单国家条件时有支付宝） | 小模型。 | **可用**：Apache-2.0，权重可下载；OpenRouter、NanoGPT 列出。 | 低优先 |
| `allenai/Olmo-Research-Preview-72B-A4B-Base` | 仅限非商业研究；禁止分发；公开发布前禁止公开结果（预计 2027-02-15 左右发布）。 | 未在上述人民币友好目录中找到 | 发布后可再看。 | **不可用**：预发布研究预览，仅限非商业研究，不符合商业化和后训练要求。 | 不建议 |
| `ServiceNow-AI/Apriel-Agent-26B-A4B-Preview` | MIT：允许商用、修改、再分发；须保留版权与许可声明。 | Featherless（账单说明列支付宝/微信） | Preview；基于 google/gemma-4-26B-A4B-it 的 Agent/工具调用后训练版。 | **可用**：MIT，权重可下载，约 51.6 GB；Featherless 列出。 | 可选 Agent 对照 |
| `LGAI-EXAONE/K-EXAONE-2.0-750B-A37B` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | 未在上述人民币友好目录中找到 | 大型，偏韩语/英语生态，中文未核实。 | **可用**：Apache-2.0，权重可下载，但约 1499 GB；本次目录未找到。 | 不建议（体积） |
| `internlm/Sage-S2.1` | 模型卡写明代码和权重按 MIT 发布；仓库未见 LICENSE 文件。 | 未在上述人民币友好目录中找到 | 模型卡标题为 Atria Dawn，称基于 GLM-5.2 的 744B MoE 做研究型 Agent。 | **可用**：模型卡声明 MIT；约 1507 GB。本次目录未找到。 | 不建议（体积） |
| `CohereLabs/command-a-plus-05-2026-bf16` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | OpenRouter（满足账单国家条件时有支付宝） | 中文能力未核实。 | **可用**：Apache-2.0，权重可下载，约 437.5 GB；OpenRouter 以 cohere/command-a-plus 列出。 | 低优先 |
| `CohereLabs/North-Mini-Code-1.0` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | 未在上述人民币友好目录中找到 | 编程专用小模型。 | **可用**：Apache-2.0，权重可下载，约 61 GB；本次目录未找到。 | 低优先 |
| `ByteDance-Seed/Seed-OSS-36B-Instruct` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | 硅基流动中国站（人民币标价） | 2025-08 发布，较旧。 | **可用**：Apache-2.0，权重可下载；硅基流动列出。 | 低优先 |
| `meituan-longcat/LongCat-2.5` | MIT：允许商用、修改、再分发；须保留版权与许可声明。 | 未在上述人民币友好目录中找到 | 超大。 | **可用**：MIT，权重可下载，但约 3562 GB；NanoGPT 列出。 | 不建议（体积） |
| `meituan-longcat/LongCat-2.0` | MIT：允许商用、修改、再分发；须保留版权与许可声明。 | 硅基流动中国站（人民币标价） | 超大。 | **可用**：MIT，权重可下载，约 3552 GB；NanoGPT、硅基流动列出。 | 不建议（体积） |
| `thinkingmachines/Inkling-2-Mini` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | OpenRouter（满足账单国家条件时有支付宝） | 模型卡称面向 Agent、工具调用和编程；有 base 版 Inkling-2-Mini-Base。 | **可用**：Apache-2.0，权重可下载，约 20.2 GB；OpenRouter、NanoGPT 以 inkling-2-mini 列出。 | 值得后续对照 |
| `thinkingmachines/Inkling-2-Small` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | OpenRouter（满足账单国家条件时有支付宝） | 较大。 | **可用**：Apache-2.0，权重可下载，约 393.5 GB；OpenRouter、NanoGPT 列出。 | 低优先 |
| `thinkingmachines/Inkling` | Apache-2.0：允许商用、修改、再分发；须保留版权与许可声明，修改文件需标注。 | OpenRouter（满足账单国家条件时有支付宝） | 超大。 | **可用**：Apache-2.0，权重可下载，但约 1905 GB；OpenRouter、NanoGPT 列出。 | 不建议（体积） |

## 7. 非开放权重或明确排除项

| 名称 | 原因 | 出现的目录 |
| --- | --- | --- |
| moonshotai/kimi-k3.2-flash（托管名） | OpenRouter 标 is_open_weight=false，HF 未找到官方权重；只有产品和 API。 | OpenRouter、NanoGPT |
| minimax/minimax-m4（托管名） | OpenRouter 标 is_open_weight=false，HF 官方组织无此权重。 | OpenRouter、NanoGPT、PPIO |
| qwen/qwen4-max、qwen/qwen3.8-max、qwen/qwen3.8-flash（托管名） | OpenRouter 标 is_open_weight=false 或无 HF id，未找到对应开放权重。 | OpenRouter、PPIO、NanoGPT |
| stepfun/step-5（托管名） | OpenRouter 标 open weight 并指向 stepfun-ai/Step-5，但该 HF 仓库本次 401，官方组织列表只有 Step-5-Preview。 | OpenRouter、NanoGPT、PPIO |
| HuggingFaceTB/SmolLM2-360M | 权重开放，但是训练方法验证模型，按任务书明确排除出 Core 候选。 | 未核对 |

## 8. 非正式模型中较值得以后对照的

以下都**不是正式候选**，不改变五席。排序依据是许可宽松、体积或在线入口、与 Genesis 能力的相关性，不是能力分数。

1. **Qwen/Qwen3.8-27B**：Apache-2.0，约 55.6 GB，五个目录都列出，其中 PPIO、硅基流动、Featherless 有人民币路径记录。此前已留作后续补充。
2. **google/gemma-4-26B-A4B-it** 与 **google/gemma-4-31B-it**：Apache-2.0，约 51.6 GB 与 62.5 GB，OpenRouter、NanoGPT、Featherless 列出。可看 Gemma 4 同代更大或 MoE 版本是否明显优于 A。
3. **deepseek-ai/DeepSeek-V4.1-Flash-1214**：MIT，最新版；约 510 GB，自托管重，但 OpenRouter、PPIO、Featherless 列出，在线对照不受体积限制。
4. **zai-org/GLM-5.3-Flash**：MIT，约 328 GB；OpenRouter、PPIO、硅基流动、Featherless 列出。注意 GLM-5.3 本体是自定义许可。
5. **thinkingmachines/Inkling-2-Mini**：Apache-2.0，约 20.2 GB，config 上下文 1M，模型卡面向 Agent 与工具调用；OpenRouter、NanoGPT 列出。
6. **inclusionAI/Ling-3.2-air**：MIT，约 129.3 GB；OpenRouter、NanoGPT、Featherless 列出。
7. **nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16**：OpenMDW-1.1，约 65.8 GB，与 B 同规模；OpenRouter、NanoGPT 列出。
8. 低成本参考：**openai/gpt-oss-20b**（Apache-2.0，约 13.8 GB）、**google/gemma-4-E4B-it**（约 16.0 GB）、**Qwen/Qwen3.5-9B**（约 19.3 GB）。
9. 在线可看但有条件：**meta-models/Muse-Glimmer-1.5-30B**，标注 Apache-2.0，但本地区下载 403，只能在线调用，不能据此确认自托管和后训练。

## 9. 尚未验证

- 所有模型的 Genesis 能力：推理、中文、Agent、编程、工具调用，均**尚未验证**，没有分数。
- 目录列出不等于可调用。此前 Featherless 对 Cascade-3 的实际调用返回未部署。
- 人民币付款方式来自平台说明，未在结账页核实。
- Muse Glimmer 的 LICENSE 与 USAGE_POLICY、Llama 社区许可、NVIDIA Nemotron Open Model License 原文，本次未读到。
- 托管目录中的 `mimo-v2.6-flash` / `mimo-v2.6-pro` 对应 RL 还是 MOPD 仓库，未核实。
- 激活参数多数来自名称或模型卡，未逐一从结构计算。
- 自托管显存、速度、并发和后训练可行性，在线目录无法回答。

## 10. 结论

在本次边界内，许可宽松且权重可下载的非正式模型很多，其中 Qwen3.8-27B、Gemma 4 26B-A4B / 31B、Inkling-2-Mini、Ling-3.2-air 体积适中；DeepSeek-V4.1-Flash-1214 和 GLM-5.3-Flash 许可宽松但体积大，更适合在线对照。正式五席保持不变。是否安排后续对照，以及是否产生任何费用，由负责人决定。
