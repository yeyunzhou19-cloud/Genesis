# 实验环境检查（2026-12-28 03:41，Asia/Shanghai）

| 项目 | 实测 |
| --- | --- |
| GPU | 无。nvidia-smi 不存在，没有 /dev/nvidia* 设备，torch.cuda.is_available() 为 False |
| GPU 互联 | 不适用（没有 GPU） |
| CPU | 8 核 Intel Xeon（KVM 虚拟机），支持 AVX-512、AMX |
| 内存 | 15.6 GB（16002 MB），无交换空间 |
| 磁盘 | /workspace 共 125 GB，检查时可用 97 GB |
| Python | 3.13.5 |
| PyTorch | 2.7.1+cpu（Genesis 原有 .venv 与本次新建的独立 venv 相同） |
| 本次新增依赖 | transformers 5.27.1、trl 1.20.0、peft 0.22.0、accelerate 1.16.0、datasets 5.2.0，装在 /workspace/core-sel-work/venv，没有改动 Genesis 原有 .venv |
| 网络 | 出口 IP 位于中国大陆（广东）。从 HF 下载 SmolLM2-135M 权重 269 MB 用时约 1.0 秒（单次测量，约 275 MB/s） |
| 模型缓存 | 开始前 ~/.cache/huggingface 中没有已下载的模型权重。本次下载了 SmolLM2-135M-Instruct 与 Qwen3-0.6B，放在 /workspace/core-sel-work/models，不进入 git |
| 费用 | 没有购买服务器，没有启动付费 GPU，没有产生额外费用 |
| 用户的其他设备 | 已登记设备：iPhone 15 Pro Max（手机，不适合训练）；BZ-20250825URGL（Windows 开发电脑，检查时未连接，未做任何操作，其 GPU 情况未知） |

## 阻塞

候选核心模型的权重文件从 8 GB（Dory2.0-4B BF16）到 60 GB 以上（30B 级 BF16），gpt-oss-120b 的 HF 格式分片约 65 GB。本机内存只有 15.6 GB，且没有 GPU。
即便用 4-bit 量化，30B 稠密模型的权重也要约 15 GB，已经接近全部内存，无法再容纳训练所需的优化器状态和激活。95B 到 120B 的 MoE 模型更大。
因此，候选核心模型的实验 0 到实验 7 在本机都无法真实执行。

## 最低硬件需求（估算，未实测）

以下按 LoRA / QLoRA 后训练估算，实际需求取决于序列长度、批量大小和框架。

| 目标 | 建议最低配置 |
| --- | --- |
| Gemma 4 12B，QLoRA（4-bit） | 1 张 24 GB GPU |
| Gemma 4 12B 或 Muse Glimmer 1.5 30B，LoRA（BF16） | 1 张 80 GB GPU（30B BF16 权重约 60 GB） |
| Nemotron Cascade-3 30B-A3B，LoRA | 1 张 80 GB GPU；Mamba 混合架构需要可用的专用内核 |
| gpt-oss-120b 或 Mistral 5 Nano 95B，LoRA | 1 张 80 GB GPU 起步，建议多卡；Mistral 5 Nano 的训练支持需先验证 |
| 教师批量生成数据 | 至少 1 张 80 GB GPU 运行 vLLM 或 SGLang；数百 B 以上的教师需要多卡 |

另外，Muse Glimmer 的权重在本机所在地区无法从 HF 下载，需要在允许下载的地区取得权重。
