# PROGRESS — gemma-4-31b

更新：2026-12-29 Asia/Shanghai

## 分支

- 工作分支：`research/genesis-gemma-4-31b`
- 父 tip：`49999d49688759a297b121b5dd7271a730718e60`（`research/genesis-gpt-oss-120b-baseline`）
- GPT-OSS baseline：保持 `49999d4`，本轮不改写
- main：`2a5d5e2`（未改）

## 本轮完成（无需 31B GPU）

- [x] D10 + `research/owner-decision-gemma-4-31b-2026-12-29.md`：记录「改」与六步
- [x] HF 元数据：IT `842da379…` / Base `5bbc2fb1…`；Apache-2.0；gated=false；safetensors ~62.55 GB
- [x] 部署工具 `tools/deploy_gemma_4_31b.py`：钉死 revision、断点续传、LFS sha256 校验、硬件门禁、dry-run launch；默认不下载
- [x] 评测：复用 `inference/run_real_eval.py`；新增 Gemma 封装与空基线表
- [x] 文档：ROADMAP / PROGRESS / HANDOFF / HARDWARE / MODEL_CARD
- [x] 保留全部 `gpt-oss-120b/` 资产

- [x] CPU 测试：`python3 -m unittest discover -s tests -v` → **77 passed / 0 failed**（`evidence/cpu-tests-2026-12-29.txt`）。含既有 GPT-OSS/题集测试 + 新增 Gemma 工具测试。工程/模拟测试，**不是** Gemma 31B 能力分。

## 未做 / 阻塞

- 未下载 IT/Base 权重（box ~57G 可用 < ~62GB+10GB 余量）
- 未真实跑 Quick60/Full300（无 GPU / 无本地端点）
- 基线分数留空
