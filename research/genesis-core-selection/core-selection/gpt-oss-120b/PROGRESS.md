# PROGRESS — gpt-oss-120b baseline

更新：2026-12-29 Asia/Shanghai

## 分支

- 工作分支：`research/genesis-gpt-oss-120b-baseline`
- 本轮父 tip：`98967756cd82f08747611ef040f4356ac08fad90`
- 决策原文所在：`research/genesis-core-benchmark-v1` @ `cdf919c`（已复制决策文件，未 merge 整支）
- main：`2a5d5e2`（未改）

## 本轮完成（无需 120B GPU）

- [x] P0-06 部署工具补齐（非仅写计划）：
  - HTTP Range 断点续传（`download_file_resumable`）；可选 `huggingface_hub.snapshot_download`
  - 钉死 revision 的 HF 清单 + LFS sha256：`tools/hf_weight_manifest_b5c939de.json`
  - 完整性校验 `verify_local_file` / `sha256_file`（tiny fixture 单测）
  - 下载门禁只看磁盘/显式安全条件，**不再**用“agent 模式”单独拒绝
  - 单卡/多卡 launch 命令写入 `launch_commands`
  - `health_check` 可对本地假 HTTP 服务单测
  - 默认仍不下载；本机未拉 ~65GB；`--start` 仍拒绝（不在此启动 vLLM）
- [x] P0-07 `inference/run_real_eval.py`：
  - 复用 `evaluators/scorer.py` / `full300_checker.py` 评分
  - `--reasoning-effort low|medium|high`
  - 按已完成 id 断点续跑
  - 真实调用失败 → 非 0 退出
  - `--simulate` 仍标 `模拟验证`
- [x] P0-03 补齐 Axolotl / LLaMA-Factory / verl / OpenRLHF 的 `key_paths` 与符号；记录 `volcengine/verl` → `verl-project/verl`
- [x] 文档：`PROGRESS.md` / `HANDOFF.md` / `REUSE_SURVEY.md` 与代码对齐；基线分数仍空
- [x] CPU 测试：`python3 -m unittest discover -s tests -v` → **65 passed / 0 failed**（`evidence/cpu-tests-2026-12-29-p0-gapclose.txt`）。工程/模拟测试，**不是** 120B 能力分。

## 未做 / 阻塞

- 未下载 120B 权重（磁盘门禁：需 ~65GB + 10GB 余量）
- 未真实跑 Quick60/Full300（无 GPU / 无本地端点）
- 未开始后训练
- 基线 `machine_accuracy` / 综合分：**空**（禁止编造）
- Windows 4008 上 Round4 进程策略：只读、不杀、不抢 GPU

## 推送回读

```bash
git ls-remote origin refs/heads/research/genesis-gpt-oss-120b-baseline
```
