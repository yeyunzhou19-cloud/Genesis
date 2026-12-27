# Genesis Core 开放权重模型选型与蒸馏验证

分支：research/genesis-core-selection（基于 de0f0ce，不合入 main）。日期：2026-12-28（Asia/Shanghai）。

## 结论先说

- 目前**没有选定** Genesis Core。候选核心模型之间还没有任何本项目的训练对比，因为本机没有 GPU，内存只有 15.6 GB。
- 已完成：候选与教师模型的真实性、许可证核对；可复用开源代码定位到 commit 和文件；Genesis 仓库与硬件检查；阶段 1 数据集；小模型工程闭环和真实小规模后训练。
- 小模型结果只证明流程能跑通，不代表核心模型的优劣。

## 候选核验摘要

| 任务书线索 | 核验结果 |
| --- | --- |
| Meta Muse Glimmer 1.5 30B | 存在，Apache 2.0。本机所在地区下载返回 403，使用政策未读到。 |
| Mistral 5 Nano 95B | 存在，仓库为 mistralai/NemoChonk-Nano-95B-A7B-Preview。自定义许可证，Preview 版，训练支持未验证。 |
| OpenAI GPT-OSS-120B | 存在，Apache 2.0，可下载，只有后训练版。 |
| NVIDIA Nemotron 系列 | 存在多个新成员，例如 Nemotron-Labs-Cascade-3-30B-A3B（OpenMDW-1.1）。 |
| Google Gemma 系列 | 当前为 Gemma 4，Apache 2.0，base 与 it 都有，不需申请。 |
| Meta Llama 系列 | 最新仍为 Llama 4。需申请下载，衍生模型命名受限。 |

下一轮建议进入对照的 3 个候选：Gemma 4 12B、gpt-oss-120b、Nemotron-Labs Cascade-3 30B-A3B。这是准入筛选，不是排名。见 roadmap/next_experiment.md。

## 阶段 1 小模型结果（测试集 195 条）

| 模型 | 答对 | 准确率 |
| --- | --- | --- |
| 未训练 SmolLM2-135M-Instruct | 2/195 | 1.03% |
| 学教师（Qwen3-0.6B）回答，种子 42 / 43 | 82 / 93 | 42.05% / 47.69% |
| 学标准答案，种子 42 / 43 | 85 / 86 | 43.59% / 44.10% |
| 教师 Qwen3-0.6B | 114/195 | 58.46% |

原来的标准答案对照因脚本错误实际学的是教师回答，已标记无效并重跑。测试集上两种学法差别不显著。详见 reports/stage1_results.md。

## 目录

- model-registry/：候选模型档案
- teacher-registry/：教师登记与能力矩阵（大教师本项目实测均为 untested）
- licenses/：许可证原文与审查摘要
- upstream-reuse/reuse_map.md：可复用代码，固定 commit、文件路径、入口
- datasets/：阶段 1 数据集与教师输出
- configs/：阶段 1 配置
- training/：exp0_engineering_check.py、train_sft.py
- evaluation/：evaluate.py、verify.py、summarize_stage1.py
- experiments/：实验 0 与阶段 1 的日志、评测结果、权重哈希（不含权重）
- evidence/：模型卡快照、HF 元数据、下载探测、LiveBench 表、上游 commit
- reports/：仓库检查、硬件、阶段 1 结果、实验状态、阻塞
- roadmap/：下一步实验

## 复现命令

工作目录 /workspace/core-sel-work，使用其中的 venv（transformers 5.27.1、trl 1.20.0、peft 0.22.0）。

```bash
B=/workspace/genesis/research/genesis-core-selection
D=$B/datasets/teacher_qwen3_0.6b/train.teacher.jsonl
# 学教师回答
python $B/training/train_sft.py --model models/SmolLM2-135M-Instruct --condition teacher_verified --data $D --out runs/s1-teacher-s42 --seed 42 --epochs 2
# 学标准答案（修正后的脚本）
python $B/training/train_sft.py --model models/SmolLM2-135M-Instruct --condition reference --match-verified --data $D --out runs/s1-reference-fixed-s42 --seed 42 --epochs 2
# 评测
python $B/evaluation/evaluate.py --model runs/s1-teacher-s42/final --label s1-teacher-s42 --inputs $B/datasets/test.inputs.jsonl --out evals/s1-teacher-s42-test
python $B/evaluation/summarize_stage1.py --evals $B/experiments/stage1/evals --out /tmp/results_stage1.json
```

种子 43 把命令中的 42 换成 43。
