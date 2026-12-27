# 核心学生模型候选档案（核验日期 2026-12-28，Asia/Shanghai）

来源：Hugging Face 官方 API 与模型卡（快照见 `evidence/`）、许可证原文（见 `licenses/`）、Artificial Analysis 排行榜页、LiveBench 2.0（2026-12-16 发布的数据表）。
任务书中的名称只当作检索线索。下面每一项都重新核对过。

“权重哈希”一栏记录的是 HF 仓库 revision（commit）以及第一个权重分片的 LFS SHA-256。完整分片清单可以从 revision 对应的 HF API 取回。本机没有下载这些大模型的权重，所以这些哈希是 HF 公布的值，不是本机重新计算的值。

## 名单逐项核验

| 任务书线索 | 是否真实存在 | 官方名称与仓库 | 结论 |
| --- | --- | --- | --- |
| Meta Muse Glimmer 1.5 30B | 存在 | Muse Glimmer 1.5，`meta-models/Muse-Glimmer-1.5-30B`，2026-12-10 发布，Meta Superintelligence Labs | 模型存在，Apache 2.0。但 HF 把该仓库标为 region:us，从本机（出口 IP 在中国大陆）下载文件返回 HTTP 403 “This model is not available in your region.”（见 `evidence/download-probes/probes.log`）。1.0 版 `meta-models/Muse-Glimmer-30B` 同样返回 403。 |
| Mistral 5 Nano 95B | 存在，但仓库名不同 | 模型卡标题为 “Mistral 5 Nano - NemoChonk 95B (Preview)”，仓库 `mistralai/NemoChonk-Nano-95B-A7B-Preview`，2026-12-17 首次发布（模型卡 changelog） | 许可证是自定义的 Mistral 5 Ecosystem Open-Weight License，不是 Apache。Preview 版。官方推荐用 Mistral 维护的 vLLM 分支推理。 |
| OpenAI GPT-OSS-120B | 存在 | `openai/gpt-oss-120b`，2025-08-04 发布 | Apache 2.0，权重可下载。只有经过后训练的版本，没有找到 base 版。 |
| NVIDIA Nemotron 系列 | 存在，且有多个新成员 | 例如 `nvidia/Nemotron-Labs-Cascade-3-30B-A3B`（2026-12-18）、`nvidia/NVIDIA-Nemotron-Labs-Dory2.0-4B-BF16`（2026-12-20）、`nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-Base-BF16` | Cascade-3 与 Dory2.0 使用 OpenMDW-1.1。Nemotron-3-Nano base 的模型卡标为 nvidia-nemotron-open-model-license。 |
| Google Gemma 系列 | 存在，当前为 Gemma 4 | `google/gemma-4-12B`（base）与 `google/gemma-4-12B-it`，2026-05-23 发布；另有 E2B、E4B、26B-A4B、31B | Apache 2.0（模型卡 license_link 指向 Gemma 4 的 Apache 2.0 说明页）。base 与 it 都有，且不需要申请。 |
| Meta Llama 系列 | 存在，但官方最新仍是 Llama 4（2025-04） | `meta-llama/Llama-4-Scout-17B-16E-Instruct`、`meta-llama/Llama-3.3-70B-Instruct` | 需要在 HF 上申请并登录才能下载（gated manual），本机请求返回 401。Llama 社区许可证要求署名 “Built with Llama”；如果用它的输出改进其他模型，模型名还必须以 “Llama” 开头。Meta 较新的开放权重已经放到 meta-models 组织下（Muse 系列）。 |

## 候选档案

| 字段 | Muse Glimmer 1.5 30B | Mistral 5 Nano 95B-A7B Preview | gpt-oss-120b | Nemotron-Labs Cascade-3 30B-A3B | Gemma 4 12B | Llama 4 Scout 17B-16E |
| --- | --- | --- | --- | --- | --- | --- |
| HF 仓库 | meta-models/Muse-Glimmer-1.5-30B | mistralai/NemoChonk-Nano-95B-A7B-Preview | openai/gpt-oss-120b | nvidia/Nemotron-Labs-Cascade-3-30B-A3B | google/gemma-4-12B / -it | meta-llama/Llama-4-Scout-17B-16E-Instruct |
| revision | 4bc2b4050e6e7ea0d989131dbe55d7eb5b1a72aa | 001e8a39c5a0559a4da5683056bcc5547f0a2a18 | b5c939de8f754692c1647ca79fbf85e8c1e70f8a | 382ac0c782af4bf77e1648df08cbfd219b99dcf1 | base 1a2c7729392586f5ecddae8807ee2ef741eabb9a；it 43c9d014b231474fa7212dbb48a762566c2b255d | 92f3b1597a195b523d8d9e5700e57e4fbb8f20d3 |
| 首个权重分片 SHA-256（HF 公布） | 92cbecd2…bdcb9 | f7a6ffbc…ba25ba3e | 69521888…3fe45969b7 | a1026e90…b4dee80f | base fe054ae0…d8c8009a；it 5a84cb31…bbff18d | bbf82815…c07d21 |
| 官方代码仓库 | github.com/meta-models/muse-inference（推理引擎） | github.com/mistral/Mistral5-NemoChonk-Preview（vLLM 分支） | github.com/openai/gpt-oss | 未单独核对 | Gemma 文档站 | 未单独核对 |
| 总参数 / 激活参数 | 29.6B（含约 1.8B 视觉编码器）/ 稠密 | 95.2B / 6.7B | 117B / 5.1B（模型卡） | 31.58B / 约 3B | 11.95B / 稠密 | 109B / 17B（名称所示） |
| 架构 | 稠密因果 Transformer，局部/全局注意力 = 3:1，带感知编码器 | MoE，512 个路由专家取 10 个，加 1 个共享专家；GDP 线性注意力混合；MTP | MoE，128 个专家取 4 个，交替滑动窗口注意力 | NemotronH 混合：23 层 Mamba、23 层 MoE、6 层注意力 | Gemma4 Unified，无独立编码器，局部/全局混合注意力 | Llama4 MoE，多模态 |
| Tokenizer | 200,000 BPE + 2,048 特殊 token（词表 202,048） | tekken，n4-v6，约 262k | 词表 201,088，harmony 格式 | 词表 131,072 | 词表 262K | Llama 分词器 |
| Base 权重 | 官方列表中没有找到 base 版 | 只有 Preview（已后训练） | 没有找到 base 版 | 有同源 base：NVIDIA-Nemotron-3-Nano-30B-A3B-Base-BF16 | 有（gemma-4-12B） | 有（Llama-4-Scout-17B-16E） |
| Instruct / 后训练权重 | 有（发布版即后训练版） | 有（Preview） | 有 | 有 | 有（-it） | 有 |
| 精度格式 | BF16；另有 NVFP4、INT4、GGUF | MXFP4 | MXFP4（MoE 权重） | BF16 | BF16；另有 QAT 量化版 | BF16 |
| 上下文长度 | 1M+ | 1M | 131,072 | 1,048,576（配置上限） | 256K | 未在本次核对（gated） |
| 多模态 | 图像、视频输入 | 图像输入 | 仅文本 | 仅文本 | 文本、图像、音频、视频输入 | 图像输入 |
| 工具调用 | 模型卡写明支持 | 支持（mistral 工具解析器） | 支持函数调用 | 支持（qwen3_coder 解析器） | 原生函数调用 | 支持 |
| 独立评测 | AA 智能指数 31.0（Xhigh）；LiveBench 2.0 见教师/评测表 | AA 智能指数 33.5（Max）；LiveBench 2.0 见评测表 | AA 页上该模型没有智能指数 | 未在 AA 开放权重前列或 LiveBench 2.0 表中找到 | AA 页上该模型没有智能指数 | AA 页上该模型没有智能指数 |
| 许可证 | Apache 2.0，另有 USAGE_POLICY（本机无法下载该文件） | Mistral 5 Ecosystem Open-Weight License | Apache 2.0 | OpenMDW-1.1 | Apache 2.0 | Llama 4 Community License |
| 商业化限制 | Apache 条款；使用政策未能读取 | 做 Model-as-a-Service，或关联方连续 12 个月总收入超过 10 亿美元，需要另签商业许可 | 无额外限制 | 无输出限制；有专利诉讼终止条款 | 无额外限制 | 月活超过 7 亿需另行申请；需署名 |
| 蒸馏与衍生模型 | 模型卡把“为下游模型开发合成训练数据”列为预期用途；使用政策未能读取 | 允许继续训练和衍生；衍生模型同样受上述收入/MaaS 条款约束 | 允许 | OpenMDW-1.1 写明对输出的使用、修改、分享不施加限制 | 允许 | 允许，但衍生模型名称须以 Llama 开头 |
| 权重文件大小（HF） | 59.6 GB | 63.3 GB | 约 65 GB（HF 格式 15 个分片）加 original/ 约 65 GB | 63.2 GB | 23.9 GB | 217 GB |
| 推理显存（厂商说法） | 量化版面向本地设备；BF16 约 60 GB | 单张 H100 或 H200 | 单张 80 GB GPU | 单卡（模型卡 vLLM 示例 tensor-parallel-size 1） | 未单独核对 | 未核对 |
| 后训练显存 | 未实测；LoRA 也需要放下 BF16 权重或量化权重 | 未实测 | 模型卡称可在单个 H100 节点上微调 | 未实测 | 未实测 | 未实测 |
| 训练框架兼容性 | transformers 主分支已有 models/muse_glimmer；vLLM、SGLang 有对应实现 | 非 transformers 格式（consolidated safetensors + params.json），官方路径是 Mistral vLLM 分支；训练支持未验证 | transformers、TRL、verl 有示例 | transformers 有 nemotron_h，但配置里带 auto_map（trust_remote_code） | transformers、Axolotl 有 gemma4-unified LoRA 示例 | transformers 有 llama4 |
| 架构扩展难度 | 中：新架构，注意力带门控 | 高：MoE + 线性注意力混合 + 自定义内核 | 中：MXFP4 MoE | 高：Mamba 混合，依赖专用内核 | 低到中：主流框架已支持 | 中 |
| 本机可下载 | 否（403 地区限制） | 元数据可访问；未下载权重 | 是（未下载，体积大） | 是（未下载） | 是（未下载） | 否（401 需授权） |

## 低成本工程对照组（不是核心大脑候选）

| 模型 | revision | 参数 | 许可证 | 用途 |
| --- | --- | --- | --- | --- |
| HuggingFaceTB/SmolLM2-135M-Instruct | 12fd25f77366fa6b3b4b768ec3050bf629380bac | 134,515,008 | Apache 2.0 | 学生，CPU 上跑工程闭环和小规模后训练 |
| Qwen/Qwen3-0.6B | c1899de289a04d12100db370d81485cdf75e47ca | 751,632,384 | Apache 2.0 | 小教师，生成并验证训练数据 |
| google/gemma-4-E2B-it | 4adf15748de9e1a0097b6274cee9c15836c41c37 | 5,123,178,051（含嵌入） | Apache 2.0 | 备选的小型 Gemma 对照，权重 10.2 GB，本次未下载 |

SmolLM2 由 Hugging Face（美国）发布，Qwen3-0.6B 由阿里巴巴发布。两者都只用于验证工程流程。

## 复核补充（2026-12-28 04:40 之后）

- 上游复用清单中的 commit、文件路径和引用行号已在本地浅克隆中逐项复查，均能对应（见 upstream-reuse/reuse_map.md）。
- 本机没有任何候选核心模型的训练结果。按准入条件（可下载、许可证允许继续训练与商业使用、框架支持）建议下一轮对照的 3 个候选为 Gemma 4 12B、gpt-oss-120b、Nemotron-Labs Cascade-3 30B-A3B。这不是排名，也不是核心大脑决定。见 roadmap/next_experiment.md。
- 独立评测成绩只引用已保存的证据文件；没有证据的格子保持“未找到”或“未核对”，没有补填。
