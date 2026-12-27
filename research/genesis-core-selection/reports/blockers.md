# 阻塞与最低硬件需求（2026-12-28）

## 阻塞 1：没有 GPU，内存不足

本机 8 核 CPU、15.6 GB 内存、无 GPU（reports/hardware_report.md）。候选核心模型的权重文件约 8 GB 到 60 GB 以上。
候选核心模型的实验 0–7 都无法在本机真实执行。没有购买或启动任何付费算力。

最低硬件（估算，未实测，按 LoRA / QLoRA）：

| 目标 | 建议最低配置 |
| --- | --- |
| Gemma 4 12B，QLoRA | 1 张 24 GB GPU（更稳妥是 48 GB） |
| Gemma 4 12B 或 30B 级模型，LoRA（BF16） | 1 张 80 GB GPU |
| Nemotron Cascade-3 30B-A3B，LoRA | 1 张 80 GB GPU，且 Mamba 专用内核可用 |
| gpt-oss-120b 或 Mistral 5 Nano 95B，LoRA | 1 张 80 GB GPU 起步，建议多卡 |
| 大教师批量生成数据 | 至少 1 张 80 GB GPU，数百 B 的教师需要多卡 |

建议的正式对照：3 个候选各做 LoRA 后训练，至少 2 个随机种子，外加基线、遗忘和泛化评测。用 1–2 张 80 GB GPU 比较现实；若只用 24–48 GB GPU，则先比较 12B 级和量化后的候选。

## 阻塞 2：Muse Glimmer 地区限制

meta-models/Muse-Glimmer-1.5-30B 和 1.0 的文件从本机下载返回 HTTP 403 “This model is not available in your region.”。需要在允许的地区取得权重。它的 USAGE_POLICY 也因此没有读到。

## 阻塞 3：Llama 需要授权

meta-llama 仓库需要在 HF 申请并登录，本机返回 401。

## 记录的代码问题

原来的标准答案对照因为脚本错误，实际训练的是教师回答。已修正并重跑，详见 reports/stage1_results.md。
