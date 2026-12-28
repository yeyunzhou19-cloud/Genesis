# 第 2 轮：A–F 对照实验（CPU 小模型，验证实验方法）

结果见 reports/round2_results.md。学生为 SmolLM2-135M-Instruct，只用于验证方法，不是 Genesis Core 候选。

## 复现命令

以下命令中的路径是本机路径。训练输出写在仓库外的 /workspace/core-sel-work/round2/runs，权重不入库。

```bash
PY=/workspace/core-sel-work/venv/bin/python
B=research/genesis-core-selection/round2
W=/workspace/core-sel-work

# 1. 生成训练、验证、测试输入，再生成 A–F 组
$PY $B/datasets/build_round2_inputs.py --stage1 research/genesis-core-selection/datasets --out $B/datasets --seed 20261229
$PY $B/datasets/build_groups.py --train $B/datasets/train.inputs.jsonl \
   --teacher1 research/genesis-core-selection/datasets/teacher_qwen3_0.6b/train.teacher.jsonl \
   --teacher2 $B/experiments/teachers/teacher2_qwen25_05b.train.jsonl --out $B/datasets/groups

# 2. 等 token 预算训练与评测（两个 worker 分摊 30 个任务）
bash $B/experiments/run_worker.sh tokens 145288 2 A:42 B:42 C:42 D:42 E:42 F:42 A:44 B:44 C:44 D:44 E:44 F:44 A:46 D:46
bash $B/experiments/run_worker.sh tokens 145288 2 A:43 B:43 C:43 D:43 E:43 F:43 A:45 B:45 C:45 D:45 E:45 F:45 B:46 C:46 E:46 F:46

# 3. 汇总
$PY $B/evaluation/summarize_round2.py --runs $W/round2/runs --evals $B/experiments/evals --inputs $B/datasets/test.inputs.jsonl --out $B/analysis/summary_round2.json
$PY $B/analysis/content_scores.py --evals $B/experiments/evals --inputs $B/datasets/test.inputs.jsonl --out $B/analysis/content_scores.json
$PY $B/analysis/subset_stats.py --evals $B/experiments/evals --test-inputs $B/datasets/test.inputs.jsonl --out $B/analysis/subset_stats.json
$PY $B/analysis/train_budget_table.py --runs $W/round2/runs --out $B/analysis/train_budget_table.json
```

等轮数对照：`run_worker.sh epochs 0 2 <任务...>`，输出标记为 ep2。本轮没有运行。

训练日志在 experiments/runs/，评测结果在 experiments/evals/，原始模型评测在 experiments/baseline/。
