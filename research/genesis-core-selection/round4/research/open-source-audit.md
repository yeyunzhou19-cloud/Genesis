# Genesis Round 4 · 开源技术调研

日期：2026-12-28（Asia/Shanghai）。调研方式：git ls-remote / 浅克隆核对 HEAD，并阅读 TRL/PEFT 源码入口。GitHub REST API 当时被限流（403），不以 API 为准。

本文件只记录拟复用或明确推迟的实现，避免只列仓库名。

## 1. 结论摘要

| 能力 | 首选复用 | 备注 |
| --- | --- | --- |
| 全参数 / LoRA 文本 SFT（A–I） | huggingface/trl SFTTrainer | 与 Round2 一致，Round4 改 GPU |
| 软目标 / logits 蒸馏（J/K） | trl.trainer.DistillationTrainer | 同词表师生；优先于手写 KL |
| On-policy 蒸馏（L） | trl.experimental.gkd.GKDTrainer 或 DistillationTrainer | 需同 vocab；8GB 上先小规模 |
| LoRA | peft.LoraConfig + get_peft_model | 1.5B 显存不够全参时 |
| 程序化核验 | 仓库内 round2/evaluation/verify2.py | 主指标不换到 lm-eval |
| Axolotl / OpenRLHF / verl | 本阶段不引入 | 依赖面过大，8GB 单卡无收益 |

## 2. 逐项

### 2.1 huggingface/trl — SFTTrainer

- 仓库：https://github.com/huggingface/trl
- Commit SHA（审计时 HEAD）：5adc89a50f2d81368871aa8bf12d0f15a69cd434
- 路径：trl/trainer/sft_trainer.py，trl/trainer/sft_config.py
- 类：SFTTrainer，SFTConfig
- 原理：对 chat prompt/completion 做因果 LM 损失；completion_only_loss=True 时 prompt 位 labels=-100。
- 可直接复用：训练循环、cosine LR、logging、save。
- 必须修改：Round2 的 use_cpu=True；Windows 下去掉 resource.getrusage；增加 bf16/fp16、gradient_checkpointing、峰值显存；保留 token-budget max_steps。
- 许可证：Apache-2.0（可商业使用，需保留声明）。
- 依赖：transformers、accelerate、datasets、torch。
- 与 Genesis：Round2 train_group.py 已验证；Round4 主路径。

### 2.2 huggingface/trl — DistillationTrainer（软目标优先）

- 同仓 SHA：5adc89a50f2d81368871aa8bf12d0f15a69cd434
- 路径：trl/trainer/distillation_trainer.py，trl/trainer/distillation_config.py
- 类：DistillationTrainer，DistillationConfig
- 原理：学生向教师下一 token 分布对齐（可温度缩放）；支持分块 logits。
- 可直接复用：同词表师生的 J/K 组。
- 必须修改：确认安装版 TRL 是否已含该模块；师生 revision 钉死；prompt mask；冻结教师。
- 限制：不同词表禁止直接对齐 token id（SmolLM 与 Qwen 不做 logits KD）。
- 许可证：Apache-2.0。

### 2.3 huggingface/trl — GKDTrainer（实验性 on-policy）

- 路径：trl/experimental/gkd/gkd_trainer.py，gkd_config.py
- 类：GKDTrainer，GKDConfig；方法 generalized_jsd_loss，compute_loss
- 原理：Generalized JSD；可用学生自生成序列（lmbda）做 on-policy。
- 源码断言：student 与 teacher vocab_size 不同则报错。
- 上游提示：部分配置更建议迁到 DistillationTrainer。
- 许可证：Apache-2.0。
- Round4：L 组小规模探索；非第一优先级。

### 2.4 huggingface/peft — LoRA

- 仓库：https://github.com/huggingface/peft
- SHA：ffbece50fa9bb146853a28e92e5cc4cb9f4a31af
- 路径：src/peft/tuners/lora/config.py（LoraConfig），src/peft/mapping_func.py（get_peft_model）
- 原理：低秩适配；训练模式 T2。
- 许可证：Apache-2.0。

### 2.5 huggingface/transformers 与 accelerate

- transformers HEAD：a4609052430032ce013f16f13701d49009257660
- accelerate HEAD：b87587b67c9ead3383f2661819544c257075a307
- 复用：AutoModelForCausalLM、AutoTokenizer、apply_chat_template、混精。
- 许可证：Apache-2.0。

### 2.6 EleutherAI/lm-evaluation-harness

- SHA：65a25f43a712bceced763bcb2a1e31e16936253f
- 用途：后续遗忘/保留评测；不替代 verify2.py 主指标。
- 许可证：MIT。

### 2.7 QwenLM/Qwen3

- SHA：7a2f61ffc7a20d47efcd2bf97f6f2bf52729042e
- 用途：模型卡/推理约定参考；权重从 Hugging Face 钉 revision 下载。
- 许可证：按具体权重卡核对。

### 2.8 明确推迟

| 项目 | SHA（审计时） | 原因 |
| --- | --- | --- |
| axolotl-ai-cloud/axolotl | d57914cf6cf5f5673faabe150560cfed84775c73 | YAML 全家桶过重 |
| OpenRLHF/OpenRLHF | 69686e5d108af8dfa7f8bcdbd9b5f741b1591a71 | Ray/DeepSpeed，超阶段目标 |
| volcengine/verl | 414dbe46c2368fe39a4a17266e327047e10067bd | 同上 |
| mlfoundations/open-instruct | 仓库 404 | 改查 allenai/open-instruct 438be18...，暂参考不引入 |
| microsoft/LMOps | 见 ls-remote 当日日志 | 非本轮最小路径 |

## 3. Soft-target 实现选择

1. 同词表师生 → DistillationTrainer（温度候选 1/2/4；权重小范围筛选）。
2. 需要 on-policy → GKD 或 Distillation on-policy，小数据试点。
3. 异词表 → 只做 sequence-level / 文本蒸馏，不做 token-id KL。

手写 Loss = α·CE + (1-α)·T²·KL(teacher_T || student_T) 仅在 TRL API 缺失或必须自定义 top-k 缓存时启用。

## 4. 与 8GB RTX 5060 的匹配

- 全参 SFT：优先 SmolLM2-135M/360M、Qwen2.5-0.5B / Qwen3-0.6B；batch=1 + grad accum。
- 1.5B：优先 LoRA 或梯度检查点；师生同卡 soft KD 可能 OOM。
- 禁止为装框架而装框架。
