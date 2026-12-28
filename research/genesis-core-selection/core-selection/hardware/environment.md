# 硬件与环境检测

> 检测时间：2026-12-29（Asia/Shanghai）  
> 证据类型：**已实际执行**（本 box）

## 本执行环境（Grok Bot box）

| 项目 | 结果 |
| --- | --- |
| CPU | Intel Xeon，8 核 |
| RAM | 15 GiB（约 13 GiB available） |
| GPU | **无**（无 nvidia-smi，无 /dev/nvidia*） |
| 磁盘 / | 128G，可用 ~117G |
| 磁盘 /workspace | 125G，可用 ~58G |
| CUDA / nvcc | 无 |
| Python | 3.13.5（系统）；torch/transformers/peft/trl/vllm 等系统级 **未安装** |
| Hugging Face 网络 | https://huggingface.co → HTTP 200 |
| 本机训练进程 | 未发现 distill/round4/torchrun 进程 |

## 负责人本机（报告值，未在本次复测）

| 项目 | 值 | 标签 |
| --- | --- | --- |
| GPU | RTX 5060 8GB | **reported-not-reverified** |
| 用途 | Round4 蒸馏等 Research 路线 | 禁止争抢 |

> Round4 PROGRESS（远端 be8fdbd）：seed 43 复现曾标记 Running。本次**不**停止、不重启、不修改该训练。

## 结论

本 box **无法**加载任一正式核心候选的 BF16/MXFP4 权重做真实推理。阶段 0/1 仅做元数据、许可证、适配层、评测集、沙箱与成本模型；真实加载留待授权租卡后。
