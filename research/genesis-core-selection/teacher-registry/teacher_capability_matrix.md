# 教师模型登记与能力矩阵（2026-12-28）

原则：教师的专长要靠实际测试来定。本项目目前没有在统一条件下测试任何大教师模型，因为本机没有 GPU，也没有获授权的推理服务。
下表中 “本项目实测” 一列全部是 untested。其余分数来自公开的独立评测 LiveBench 2.0（数据表日期 20261216，原始文件见 `evidence/livebench_20261216_table.csv`），只作为参考，不能代替本项目的测试。

## 教师登记

| 教师 | HF 仓库 | revision | 许可证（HF 标注） | 权重文件大小 | 蒸馏相关条款 |
| --- | --- | --- | --- | --- | --- |
| DeepSeek V4.1 Flash 1214 | deepseek-ai/DeepSeek-V4.1-Flash-1214 | 1589ebaad349c28fa53ee02584ff0b48c1728522 | MIT | 510 GB | MIT，宽松 |
| Qwen4 35B-A3B | Qwen/Qwen4-35B-A3B | c93e56b88723044caa5fb44d752795e41f7a0cc8 | Apache 2.0 | 113.7 GB | 宽松 |
| Qwen3.8 27B | Qwen/Qwen3.8-27B | 37561816e66b5b9153b1b64c10968c18c1e6f4a0 | Apache 2.0 | 55.6 GB | 宽松 |
| Kimi K3.1 Pro | moonshotai/Kimi-K3.1-Pro | c51ef0766d2cef8b78c972f97710245f9866c939 | Kimi K3.1-Pro License | 1,561 GB | 允许微调和衍生；做 MaaS 且年收入超过 2,000 万美元需另签协议；大规模商用需展示名称 |
| GLM-5.4 | zai-org/GLM-5.4 | e123c583d8cea643b7fec941d9b4b925a4ca4c2b | GLM-5.4 License（license: other） | 780 GB | 允许微调和衍生；做 MaaS 且年收入超过 10 亿美元需通过 Z.AI 安全审查 |
| GLM-5.3-Flash | zai-org/GLM-5.3-Flash | 46a050bec13002ad29ee795c16e61cf4fa3c4a9c | MIT | 328 GB | 宽松 |
| MiniMax M3.1 Flash | MiniMaxAI/MiniMax-M3.1-Flash | ce7f4df87d2e05262f5775f373dac4772f134041 | MiniMax Community License | 252 GB | 授权文字限定为非商业目的；商业使用需署名并通知 MiniMax，年收入超过 2,000 万美元需事先书面授权。用作商业 Genesis 的教师之前需要法务确认 |
| gpt-oss-120b | openai/gpt-oss-120b | b5c939de8f754692c1647ca79fbf85e8c1e70f8a | Apache 2.0 | 见候选档案 | 宽松 |
| Mistral 5 Nano | mistralai/NemoChonk-Nano-95B-A7B-Preview | 001e8a39c5a0559a4da5683056bcc5547f0a2a18 | Mistral 5 Ecosystem Open-Weight License | 63.3 GB | 允许衍生；MaaS 或年收入超过 10 亿美元需另签 |
| Nemotron Cascade-3 | nvidia/Nemotron-Labs-Cascade-3-30B-A3B | 382ac0c782af4bf77e1648df08cbfd219b99dcf1 | OpenMDW-1.1 | 63.2 GB | 对输出不施加限制 |
| Gemma 4 31B-it | google/gemma-4-31B-it | 842da3794eaa0b77d5f08bae87a17459d91ff475 | Apache 2.0 | 62.6 GB | 宽松 |
| Llama 3.3 70B / Llama 4 | meta-llama/... | 见候选档案 | Llama 社区许可证 | — | 可用输出训练其他模型，但需署名，且被改进的模型名称须以 “Llama” 开头；下载需授权 |
| Muse Glimmer 1.5 | meta-models/Muse-Glimmer-1.5-30B | 4bc2b4050e6e7ea0d989131dbe55d7eb5b1a72aa | Apache 2.0 | 59.6 GB | 本机无法下载；使用政策未读取 |
| Qwen3-0.6B（小教师，工程对照） | Qwen/Qwen3-0.6B | c1899de289a04d12100db370d81485cdf75e47ca | Apache 2.0 | 1.5 GB | 宽松。本次实际用作小教师 |

闭源模型：本项目没有调用任何闭源模型生成训练数据。

## 能力矩阵

LiveBench 2.0 的列为 long_agentic、reasoning、coding、browser、data_analysis、research、design。任务书要求的“不确定性表达”“错误识别与纠正”“工具调用”“多模态理解”在这张表里没有直接对应的列，因此记为 untested。
表中没有出现的模型记为 “未列入”。

| 教师 | LiveBench long_agentic | reasoning | coding | browser | data_analysis | research | design | 本项目实测（全部 11 项能力） |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| deepseek-v4.1-flash-1214 | 45.8 | 91.1 | 67.3 | 70.8 | 79.4 | 82.4 | 77.3 | untested |
| qwen4-35b-a3b | 24.7 | 75.8 | 53.1 | 49.9 | 74.2 | 77.5 | 73.2 | untested |
| kimi-k3.1-pro | 38.7 | 91.1 | 51.0 | 75.9 | 79.1 | 82.1 | 76.3 | untested |
| glm-5.4 | 41.3 | 85.2 | 60.4 | 64.5 | 72.2 | 86.0 | 75.8 | untested |
| glm-5.3-flash | 20.7 | 77.6 | 63.4 | 59.8 | 76.4 | 73.9 | 73.7 | untested |
| minimax-m3.1-flash | 25.7 | 82.9 | 53.7 | 80.6 | 71.4 | 76.7 | 71.6 | untested |
| mistral-5-nano | 39.5 | 90.1 | 61.5 | 58.0 | 78.6 | 68.4 | 76.4 | untested |
| muse-glimmer-1.5 | 37.0 | 86.9 | 55.6 | 48.4 | 77.2 | 81.3 | 66.3 | untested |
| gpt-oss-120b | 未列入 | 未列入 | 未列入 | 未列入 | 未列入 | 未列入 | 未列入 | untested |
| Gemma 4 | 未列入 | 未列入 | 未列入 | 未列入 | 未列入 | 未列入 | 未列入 | untested |
| Nemotron Cascade-3 | 未列入 | 未列入 | 未列入 | 未列入 | 未列入 | 未列入 | 未列入 | untested |
| Llama | 未列入 | 未列入 | 未列入 | 未列入 | 未列入 | 未列入 | 未列入 | untested |

## 小教师在本项目任务上的实测（工程对照）

Qwen3-0.6B，贪心解码，关闭思考模式，用程序核对答案。

| 任务 | 训练集 1,000 条中答对 | 验证集 150 条中答对 | 测试集 195 条中答对 |
| --- | --- | --- | --- |
| math_word_add | 189/200 | 27/30 | 38/40 |
| math_word_mul | 199/200 | 29/30 | 40/40 |
| logic_ordering | 143/200 | 11/30 | 22/40 |
| code_output | 156/200 | 0/30 | 3/35 |
| instruction_format | 80/200 | 12/30 | 11/40 |
| 合计 | 767/1000 | 79/150 | 114/195 |

验证集的 code_output 换成了 `print(x * y - x)` 这种形式，小教师 30 条全错。这说明教师在某一类题上的可靠性必须逐类检查，不能只看总分。
