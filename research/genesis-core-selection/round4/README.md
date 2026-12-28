# Genesis Round 4 — Distillation & Capacity

独立目录，不覆盖 round2/round3。目标：在可复现对照下回答学生容量、全参 vs 冻结、教师解释、多教师与软目标蒸馏是否值得继续作为核心路线。

## 当前状态

见 [PROGRESS.md](PROGRESS.md)。

## 已完成文档

- [research/open-source-audit.md](research/open-source-audit.md)
- [research/reuse-manifest.json](research/reuse-manifest.json)
- [audit/previous-rounds-audit.md](audit/previous-rounds-audit.md)

## 代码入口

- `training/train_sft.py` — GPU/CPU 全参或 LoRA SFT（T3/T2）
- `evaluation/evaluate_sft.py` — 自由生成 + 严格/内容分
- `evaluation/verify2.py` — 自 round2 复用的核验
- `datasets/build_hidden_test.py` — 新建隐藏测试集（不复用旧 test）

## 硬件

- 用户桌面 RTX 5060 8GB（拟作训练机）
- 云盒无 GPU（文档与编排）

## 禁止

不改 main；不上传权重；不租付费算力；不删历史实验。
