# PROGRESS — gpt-oss-120b baseline

更新：2026-12-29 Asia/Shanghai

## 分支

- 工作分支：`research/genesis-gpt-oss-120b-baseline`
- 本轮开始 tip：`b17faf849e19fb07a3453142c2a0a57ecfe16ccc`
- 决策原文所在：`research/genesis-core-benchmark-v1` @ `cdf919c`（已复制决策文件，未 merge 整支）
- main：`2a5d5e2`（未改）

## 本轮完成（无需 120B GPU）

- [x] 新建 worktree `/workspace/genesis-gpt-oss-120b-baseline`（未改另外三个 checkout）
- [x] P0-01 资产清单 `ASSET_INVENTORY.md`（含 SmolLM2 教师结论引用）
- [x] P0-02 D8 复制 + D9 正式路线
- [x] P0-03 `REUSE_SURVEY.md/.json`（含实际 SHA；search 限流处标尚未验证）
- [x] P0-05/10 硬件检测工具与要求文档；box 与 Windows 4008 只读测量
- [x] P0-06 `tools/deploy_gpt_oss_120b.py` + 更新 `run_openai_server.sh`
- [x] P0-07 `inference/run_real_eval.py`（模拟必须 --simulate）
- [x] P0-08 本目录文档与实验登记（无能力分数）
- [x] P0-09 `tools/posttrain_compat_check.py`
- [x] P0-04 CPU 测试：`python3 -m unittest discover -s tests -v` → **58 passed / 0 failed**（evidence/cpu-tests-2026-12-29.txt）。含原有测试 + `test_gpt_oss_120b_tooling.py`。全部为工程/模拟测试，**不是** 120B 能力分。

## 未做 / 阻塞

- 未下载 120B 权重（box 无 GPU；/workspace 约 57G 空闲，不够稳妥放下 ~65G + 余量）
- 未真实跑 Quick60/Full300（无端点）
- 未开始后训练
- Windows 4008 上 Round4 `evaluate_sft.py` 进程仍在，未触碰

## 推送回读

```bash
git ls-remote origin refs/heads/research/genesis-gpt-oss-120b-baseline
```
