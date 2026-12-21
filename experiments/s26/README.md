# S26 零额外读出头（1.0× Head）的隐藏状态动态分配与多种子对照

## 研究问题

在 S25 中，`entropy` 和 `lowprob` 需要在每个位置先调用一次 `model.head(y)` 算不确定性，选中加步后再对额外步调用一次 `model.head(extra)`，导致平均读出头开销达 **1.5×**（CPU 单线程耗时比随机高 28%–40%），同时汉字命中率没有稳定跑赢随机或一二交替。

S26 做两件事：
1. **去掉额外 `model.head` 投影**：改为直接基于因果隐藏状态打分（`hnorm`: `||y_t||_2`，`hdelta`: `||y_t - y_{t-1}||_2`），严格保证每位置只调用 **1.0×** `model.head`。
2. **补多种子对照**：在相同的 32 次额外更新预算下，同时评估 3 组独立随机安排（`random_1` / `random_2` / `random_3`）以及 `alt12` / `alt21`，检验交替调度相对于随机的优势是否稳定。

## 与 S25 相比的工程改进

- 移除 `ev.ROOT = ROOT` 的全局状态覆盖，改为显式 `--out-dir` 参数。
- 全部文件读写显式指定 `encoding='utf-8'`。
- 临时张量跟随输入设备（`device=emb.device`）。
- 单元测试新增 `test_single_head_call_per_position`，断言整个 64 字符序列上 `model.head` 恰好被调用 64 次。

## 网页一键运行（无电脑可用 GitHub Actions）

将本目录和 `.github/workflows/genesis-s26.yml` 放到仓库后，打开 GitHub 仓库的 **Actions** 页面 → 选择 **Genesis S26** → 点击 **Run workflow**，运行结束后即可在页面底部下载 `s26-results`（包含 `pooled.csv`、`paired.csv`、`fragments.csv`、`timing.csv`）。

## 本地复核命令

```bash
cd experiments/s26
python -m unittest -v
python study26.py score time
```
