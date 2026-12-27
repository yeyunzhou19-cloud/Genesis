# 阶段 1 实验记录

- 实验编号：stage1-cpu-control（含 exp0-smollm2-135m-lora、exp0-smollm2-135m-full）
- 代码版本：分支 research/genesis-core-selection，基于 de0f0ce。训练时脚本尚未提交；修正后的 train_sft.py 在本分支提交中。原来的脚本逻辑见 reports/stage1_results.md 的问题说明。
- 学生：HuggingFaceTB/SmolLM2-135M-Instruct @ 12fd25f77366fa6b3b4b768ec3050bf629380bac，本地权重 SHA-256 5af571cbf074e6d21a03528d2330792e532ca608f24ac70a143f6b369968ab8c
- 教师：Qwen/Qwen3-0.6B @ c1899de289a04d12100db370d81485cdf75e47ca，本地权重 SHA-256 f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b
- 数据集：teacher_qwen3_0.6b/train.teacher.jsonl SHA-256 7ec33bc9095e7eac0d56f0d3df840ea7b74fb4fc5803a1f24e5625ce8ef9415d；test.inputs.jsonl SHA-256 22b7a2685102492f69d6fcc4cc84acdd18c261a17befce2074bc75fa1dd779ed
- 配置：configs/stage1_cpu_control.toml
- 随机种子：42、43
- 环境：Python 3.13.5，torch 2.7.1+cpu，transformers 5.27.1，trl 1.20.0，8 核 CPU，15.6 GB 内存
- GPU：无
- 失败与问题：s1-reference-s42、s1-reference-s43 因 --match-verified 逻辑错误而与教师条件重复，判为无效对照；修正后重跑 s1-reference-fixed-s42、s1-reference-fixed-s43。之前的流程在 04:09 左右被中断时，s1-reference-s43 仍在运行，之后正常跑完，没有重跑。
- 评测过程说明：先前启动的 run_stage1.sh 在训练结束后自动开始评测教师条件。修正对照的训练与它同时运行约 3 分钟，为避免 CPU 争抢，暂停了该评测进程，训练恢复正常速度后继续该评测。随后本流程准备重复评测教师条件时，停止了这次重复评测，保留先前流程的评测结果。s1-teacher-s42 测试集评测的耗时 984.9 秒包含暂停时间。评测结果文件完整：195 条，sample_id 无重复。
- 检查点哈希：checkpoint_sha256.txt
- 结果：results_stage1.json、../../reports/stage1_results.md
