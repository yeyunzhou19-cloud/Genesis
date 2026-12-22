# Genesis 实验管理器 · CPU 版

基于研究分支 042d721。只新增文件，不改变 genesis.training、历史实验或现有训练目录。Linux，Python 3.12。先按仓库 README 安装项目并准备 CTM。以下在仓库根目录执行。

```bash
export PYTHONPATH="$PWD/runs/upstream:$PWD/src"
python lab/data.py  # 仅首次生成，拒绝覆盖
python lab/run.py plan lab/smoke.toml runs/lab-fixtures/{train,id,ood}
python lab/run.py run lab/smoke.toml runs/lab-fixtures/{train,id,ood}
python lab/run.py inspect runs/genesis-lab
python lab/scaling.py lab/evidence/report.json
python -m unittest discover -s tests -p test_lab.py -v
```

inspect 可指定另一训练的输出目录，只读 metrics.csv，依次显示路径、步数、训练损失、验证损失、准确率。不能据此判断进程存活。无需加载模型。plan 不启动训练。run 单线程串行，按模型、宽度、种子枚举。复制 TOML 可调整预算及每小时单价，零表示未计价。用三个不同 UTF-8 文件替换样例，顺序为训练语料、同分布留出集、分布外留出集。拒绝完全相同或整段出现在训练中的测试文件，仍需自行按来源去重并定义分布差异。

## 结果与恢复

runs/genesis-lab 下实验目录取决于配置、数据、模块哈希和 PyTorch 版本。相同目录用排他锁，重复运行跳过已完成种子，未完成种子使用 last.pt 续训。硬中断后可重跑同一命令，最后未保存区间会重算。只使用可信的本地检查点。单种子失败时停止，保留错误类型。报告逐次原子更新，completed 等于 planned 才算全量完成。秒数含训练与评测，不含进程启动，强制终止可能漏计。权重留在本地，各结果记录最佳权重摘要。

最佳模型仅按原训练器内部验证损失选择。留出集固定长度分窗，忽略不足整窗的尾部，未知目标不计分，报告覆盖率。相同权重分别固定一步和两步，delta 为两步减一步。报告含跨种子均值和样本标准差。scaling.py 接受新实验的 report.json，按模型计算固定更新预算下验证损失与参数量的双对数斜率。两点只能描述变化，不能据此外推。

## 首轮流程验证

[evidence/report.json](evidence/report.json) · [配置和指纹](evidence/manifest.json) · [趋势](evidence/trends.json) · [测试](evidence/tests.txt)

8 个符号，15% 概率随机重置。训练和同分布集正向递增，分布外集反向递减。每组 3 个种子，每次仅 12 次参数更新。表内为平均准确率百分比。

| 模型 | 宽度 | 参数 | 同分布一步 | 同分布两步 | 反向一步 | 反向两步 |
|---|---:|---:|---:|---:|---:|---:|
| CTM | 16 | 1401 | 14.13 | 26.24 | 10.42 | 9.31 |
| CTM | 32 | 4329 | 31.45 | 44.92 | 10.35 | 4.23 |
| GRU | 16 | 1961 | 40.10 | 42.51 | 6.64 | 9.11 |
| GRU | 32 | 6985 | 84.90 | 87.24 | 2.15 | 1.82 |

反向集直接改变预测规则。模型对正向规律学得越牢，反向得分可能越低。此实验仅验证管理流程，未匹配参数量或计算量，不能证明架构优劣。独立于 S30 和其他在训任务。
