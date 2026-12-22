# Genesis Lab v4 · 实验记录和累计预算

[入口代码](../../memory.py) · [本地测试](tests.txt) · [账本](ledger.json)

从 v1 主报告、v2 搜索、v3 早停和新种子对照中重建 72 个独立训练标识。相同实验的不同来源作为多条观察保留。v2 独立复测不含完整训练指纹，未导入。v4 额外完成两个新种子任务，原运行目录可查询 74 条。GitHub 保存指标证据，未上传二进制权重。新环境默认从 72 条历史记录开始。

| 实测 | 复用 | 新训练 | 暂缓 | 累计扣除步数 |
|---|---:|---:|---:|---:|
| [零预算预览](reuse.json) | 36 | 0 | 0 | 0 |
| [上限 12](limited.json) | 4 | 1 | 1 | 12 |
| [上限提高到 24](extended.json) | 5 | 1 | 0 | 24 |
| [原样重复](repeat.json) | 6 | 0 | 0 | 24 |

仅复用末步验证损失。最佳步、早停中间值和独立测试指标不能代用。多个末步结果差异超过 1e-6 时暂停。任务由训练语料摘要、模型、种子、训练超参、PyTorch 版本和相关训练源码标识。未记录 CPU 型号和全部系统依赖。重复命中不生成新权重，也不代表独立复现。只有所有候选的种子齐全才显示最终推荐。

## 复现

在项目根目录按主 README 安装依赖并准备 CTM。首次缺少样本时执行 python lab/data.py。以下命令以全新的 v4 工作目录为例。

```bash
export PYTHONPATH="$PWD/runs/upstream:$PWD/src"
python -m lab.memory query --model ctm --seed 42
python -m lab.memory plan lab/search.toml runs/lab-fixtures/train --cap 0
for cap in 12 24 24; do
  python -m lab.memory run lab/evidence/v4/mixed.toml runs/lab-fixtures/train --cap "$cap"
done
python -m unittest discover -s tests -p test_memory.py -v
```

plan 只预览，不扣预算。run 使用独立的 runs/genesis-memory 目录和排他锁。上限按该目录累计参数更新步数计算，只约束此入口，不代表费用或时间。先预扣整项剩余步数，额度不足则跳过并继续检查其他任务。中断不自动退款，重试按检查点剩余步数另扣，避免低估开销。账本记录失败类别和建议。仅使用可信本地检查点。当前不接管其他训练进程。
