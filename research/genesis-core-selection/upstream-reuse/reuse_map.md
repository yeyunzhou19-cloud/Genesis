# 上游开源复用清单（固定到 commit，2026-12-28）

commit 取自各仓库默认分支在 2026-12-28 的最新提交（GitHub API，记录见 `evidence/upstream_github_pins.json`）。文件路径和入口是在对应 commit 的浅克隆里实际查到的。
本项目没有把任何第三方仓库复制进来，只通过 pip 安装官方发布版调用。

本次实际使用的发布版：transformers 5.27.1、trl 1.20.0、peft 0.22.0、accelerate 1.16.0、datasets 5.2.0、torch 2.7.1+cpu。

| 能力 | 仓库 | 固定 commit | 文件路径 | 类 / 函数 / 入口 | 可直接复用范围 | 所需适配 | 依赖 | 许可证 | 测试方法 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 模型加载、推理、保存 | https://github.com/huggingface/transformers | f49b28caecaa62d8ada68f639d06aad8b2aea7b6（主分支版本号 5.28.0.dev0） | src/transformers/models/muse_glimmer/modeling_muse_glimmer.py；models/gemma4_unified/modeling_gemma4_unified.py；models/gpt_oss/modeling_gpt_oss.py；models/nemotron_h/modeling_nemotron_h.py | AutoModelForCausalLM.from_pretrained、AutoTokenizer、GenerationMixin.generate、save_pretrained | 加载、生成、保存检查点 | Muse 权重本机下载受限；NemotronH 配置含 auto_map，需要 trust_remote_code；Mistral 5 Nano 为 Mistral 原生格式 | torch、safetensors、tokenizers | Apache-2.0 | 实验 0 的加载与推理步骤 |
| 监督微调 / 蒸馏数据训练 | https://github.com/huggingface/trl | 651791eb03249025d946a7a951d9fdc3ece28ec7 | trl/trainer/sft_trainer.py（第 580 行 class SFTTrainer）；trl/trainer/sft_config.py（第 25 行 class SFTConfig，第 267 行 completion_only_loss） | SFTTrainer、SFTConfig | prompt/completion 格式数据、只对回答部分计算损失、保存与恢复 | 把 Genesis 数据字段转成 prompt/completion 对话格式 | transformers、accelerate、datasets、peft（可选） | Apache-2.0 | 本次阶段 1 训练已实际调用（见 experiments/） |
| 在线蒸馏（教师 logits） | https://github.com/huggingface/trl | 651791eb03249025d946a7a951d9fdc3ece28ec7 | trl/trainer/distillation_trainer.py（第 240 行 class DistillationTrainer）；trl/trainer/distillation_config.py（第 24 行 class DistillationConfig） | DistillationTrainer、DistillationConfig（teacher_model_name_or_path 可为多个教师的映射，数据中用 teacher_id 选择教师） | 单教师和多教师的在线蒸馏 | 需要教师与学生同时放入显存；教师和学生词表不同的情况需先验证是否支持 | 同上 | Apache-2.0 | 在 GPU 上用小模型做一次冒烟训练 |
| 偏好优化 | https://github.com/huggingface/trl | 同上 | trl/trainer/dpo_trainer.py（第 445 行 class DPOTrainer） | DPOTrainer | 后续偏好优化阶段 | 需要偏好数据 | 同上 | Apache-2.0 | 后续阶段 |
| LoRA / QLoRA | https://github.com/huggingface/peft | ffbece50fa9bb146853a28e92e5cc4cb9f4a31af | src/peft/tuners/lora/config.py（第 685 行 class LoraConfig）；src/peft/mapping_func.py（第 111 行 get_peft_model） | LoraConfig、get_peft_model、PeftModel.from_pretrained、merge_and_unload | LoRA 注入、保存、合并 | MoE 模型的 target_modules 需按模型确认（TRL 注释提到 peft<0.22 对部分 MoE 的映射问题） | transformers | Apache-2.0 | 实验 0 的 LoRA 路径已实际跑通 |
| 设备与分布式 | https://github.com/huggingface/accelerate | b87587b67c9ead3383f2661819544c257075a307 | src/accelerate/accelerator.py（第 178 行 class Accelerator） | Accelerator | 多卡、混合精度 | GPU 环境再配置 | torch | Apache-2.0 | 训练启动日志 |
| 数据集 | https://github.com/huggingface/datasets | adb6f8cb62607f6f13440a474a4b02877f81fc72 | src/datasets/load.py（第 1352 行 load_dataset） | load_dataset、Dataset.from_list | 数据加载 | 字段映射 | pyarrow | Apache-2.0 | 本次训练已使用 Dataset.from_list |
| 配置式 SFT | https://github.com/hiyouga/LLaMA-Factory | 6f0ec85c4aca070985c00aaf9f4984f6d84bc759 | src/llamafactory/train/sft/workflow.py（第 41 行 run_sft）；src/llamafactory/train/sft/trainer.py（第 48 行 CustomSeq2SeqTrainer） | llamafactory-cli train <yaml> | 多种模型的 LoRA/QLoRA 配置 | 新架构是否在其支持列表中需逐个核对 | transformers、peft、trl | Apache-2.0 | 小样本 SFT 冒烟 |
| 配置式训练 | https://github.com/axolotl-ai-cloud/axolotl | d57914cf6cf5f5673faabe150560cfed84775c73 | src/axolotl/cli/train.py（第 43 行 do_train）；examples/gemma4-unified/12b-text-lora.yaml | axolotl train config.yaml | 已有 Gemma 4 12B LoRA 示例配置 | 按 GPU 修改 batch 与并行设置 | transformers、peft | Apache-2.0 | 用示例配置做冒烟 |
| 低显存微调 | https://github.com/unslothai/unsloth | 565c35925159d89c62200c9c50a97243be4ed94c | unsloth/models/loader.py（第 2312 行 class FastLanguageModel） | FastLanguageModel.from_pretrained、get_peft_model | 单卡低显存 LoRA | 需要 GPU；新架构支持情况需核对 | torch、CUDA | Apache-2.0（仓库标注） | GPU 上冒烟 |
| RL / SFT | https://github.com/OpenRLHF/OpenRLHF | 69686e5d108af8dfa7f8bcdbd9b5f741b1591a71 | openrlhf/cli/train_sft.py（第 12 行 train）；openrlhf/trainer/sft_trainer.py | train_sft | 后续 RL 阶段 | 需要 GPU 集群 | ray、vllm | Apache-2.0 | 后续阶段 |
| RL / 蒸馏 | https://github.com/volcengine/verl | 8cbf2fe24c5eaf359170a88ca4c6ef715411b9d3 | verl/trainer/sft_trainer.py（第 50 行 class SFTTrainer）；verl/trainer/distillation/；examples/grpo_trainer/run_gpt_oss_20b_fsdp.sh | main_ppo、SFTTrainer | 有 gpt-oss 与 Nemotron Nano 的示例 | 需要 GPU | ray、vllm/sglang | Apache-2.0 | 后续阶段 |
| NVIDIA 训练栈 | https://github.com/NVIDIA-NeMo/NeMo | a95306824ab8fc6c5b1c875866cf47f2016a0346 | nemo/collections/ | NeMo 各 collection | Nemotron 系列训练 | 需要 GPU | torch | Apache-2.0 | 后续阶段 |
| 大规模训练 | https://github.com/NVIDIA/Megatron-LM | 30968f9bbd225ba6d1aeeeb0ee060de394b23083 | megatron/core/ | Megatron Core | 大规模并行训练 | 需要多卡 | torch | GitHub 标注 NOASSERTION（文件头为 NVIDIA BSD 风格声明，需人工确认） | 后续阶段 |
| 显存优化 | https://github.com/microsoft/DeepSpeed | f0a9f58c991130c9d6a7370dba37056383c236b0 | deepspeed/runtime/zero/ | ZeRO | 多卡显存切分 | 需要 GPU | torch | Apache-2.0 | 后续阶段 |
| 标准评测 | https://github.com/EleutherAI/lm-evaluation-harness | 65a25f43a712bceced763bcb2a1e31e16936253f | lm_eval/evaluator.py（第 55 行 simple_evaluate） | lm_eval CLI、simple_evaluate | 通用知识、数学等基准 | 为推理模型设置聊天模板与生成长度 | transformers、vllm | MIT | 在 GPU 上跑小基准 |
| 评测 | https://github.com/huggingface/lighteval | b97a6533bec22c4184b88526366fdf5d73d502c9 | src/lighteval/pipeline.py（第 117 行 class Pipeline） | lighteval CLI、Pipeline | 多后端评测 | 同上 | transformers、accelerate | MIT | 同上 |
| 推理服务 | https://github.com/vllm-project/vllm | 15ed2a49b51113cbb94e5f10b1c2ad35ef31a034 | vllm/model_executor/models/registry.py（第 205 行 MuseGlimmerForCausalLM）；models/gemma4_unified.py；models/gpt_oss.py；models/dory.py | vllm serve、LLM | 教师批量生成 | 需要 GPU | CUDA | Apache-2.0 | 启动服务并请求一次 |
| 推理服务 | https://github.com/sgl-project/sglang | bc47ea1aa125e400342095b3cf0e6f550b9614f2 | python/sglang/srt/models/muse_glimmer.py；gemma4_unified.py；gpt_oss.py；nemotron_h.py | sglang serve | 教师批量生成 | 需要 GPU | CUDA | Apache-2.0 | 同上 |
| 权重融合 | https://github.com/arcee-ai/mergekit | add55c029182bbbc6f45b8867eee160ff0195bfe | mergekit/scripts/run_yaml.py（第 17 行 main，命令 mergekit-yaml） | mergekit-yaml | 仅保留为独立研究方向 | 本阶段不做异构权重融合 | torch | LGPL-3.0 | 不在本阶段 |

结论：阶段 1 的训练、LoRA、保存与恢复直接使用 TRL + PEFT + Transformers，已经在本机实际跑通。教师 logits 蒸馏可以用 TRL 的 DistillationTrainer，但它需要 GPU，并且要先确认教师与学生词表不同的情况。

## 复核（2026-12-28）

在 /workspace/core-sel-work/upstream 的 18 个浅克隆中重新核对：每个仓库的 HEAD 与上表固定 commit 一致；上表列出的文件路径都存在；引用的行号（SFTTrainer 第 580 行、SFTConfig 第 25 行、completion_only_loss 第 267 行、DistillationTrainer 第 240 行、DistillationConfig 第 24 行、DPOTrainer 第 445 行、LoraConfig 第 685 行、get_peft_model 第 111 行、Accelerator 第 178 行、load_dataset 第 1352 行、run_sft 第 41 行、CustomSeq2SeqTrainer 第 48 行、do_train 第 43 行、FastLanguageModel 第 2312 行、OpenRLHF train 第 12 行、verl SFTTrainer 第 50 行、simple_evaluate 第 55 行、lighteval Pipeline 第 117 行、mergekit main 第 17 行、vLLM registry 第 205 行）都指向所述定义。
NeMo 与 DeepSpeed 在表中只给到目录（nemo/collections/、deepspeed/runtime/zero/），这两个目录存在，但没有定位到具体类，后续使用前需再细化。Megatron-LM 许可证仍需人工确认。
