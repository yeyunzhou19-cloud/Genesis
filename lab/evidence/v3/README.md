# Genesis Lab v3 · 分阶段筛选与诊断

独立 CPU 入口，沿用原训练器、语料和第 12 步余弦调度终点。每组固定模型和宽度，只比较学习率。第 4 步用 3 个种子的验证损失均值加样本标准差排序，保留前两名及边界同分项。保留者从检查点继续。测试集不参与决策。

| 实验 | 随机种子 | 实际更新步数 | 错过组内最终最优 |
|---|---|---:|---:|
| [历史完整训练回放](replay.json) | 42–44 | 432（历史） | 0/4 |
| [实际早停](race.json) | 42–44 | 336 | 对照历史为 0/4 |
| [新种子完整训练回放](control.json) | 71–73 | 432 | 0/4 |

早停运行按计划减少 96 次参数更新（22.2%）。第 4 步的 36 个和第 12 步的 24 个验证损失均与历史一致。额外诊断和恢复也有耗时，未测墙钟加速。新种子复核沿用同一合成语料，不能保证在慢收敛任务上同样有效。回放 curves 按模型、宽度、学习率的笛卡尔积排序，每项依次是首个验证步和最终步的种子数组。

两种架构组内领先配置均达到宽度 32、学习率 0.01 的搜索上限。建议先延长完整训练，补测临近学习率和参数量接近的对照。建议由规则生成，未自动应用。

## 复现

按项目说明安装并准备 CTM，仓库根目录运行。语料不存在时先执行 python lab/data.py。

```bash
export PYTHONPATH="$PWD/runs/upstream:$PWD/src"
python -m lab.diagnose --train runs/lab-fixtures/train
python -m lab.search lab/evidence/v3/control.toml runs/lab-fixtures/train
python -m unittest discover -s tests -p test_diagnose.py -v
```

把完整搜索输出目录传给 python -m lab.diagnose --replay 即可回放。早停报告保存在 runs/genesis-race 下的独立目录。训练或读取指标异常时记录任务、种子、阶段、异常类别和建议并停止，修复原因后可重跑同一命令。重跑会重建报告，如需保留失败记录请先归档。类别为初步诊断，不能替代堆栈分析。[本地测试日志](tests.txt) 包含人工注入数值异常、重试、重复运行及后期反超案例。
