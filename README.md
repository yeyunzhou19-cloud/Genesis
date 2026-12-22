# Genesis

研究固定参数规模下，增加内部计算步数能否改善推理表现。实验覆盖前缀奇偶性、延迟复制、关联检索和连续学习。

## v0.1 研究工具包

[公共模块](src/genesis/) · [自动测试](tests/) · [双模型重放与轻量决策器](benchmarks/README.md) · [S26 外部记忆](experiments/s26/README.md) · [S25 在线决策](experiments/s25/README.md)

新代码使用独立安装的 genesis 包。GRU 和 CTM 共用变步长前向接口、轻量决策器、分区记忆和训练恢复。CTM 需要单独准备上游依赖。S1–S41 保留原脚本、依赖说明和校验值。另有一条从 S18 分出的[独立 S19 研究路线](https://github.com/yeyunzhou19-cloud/Genesis/tree/research/genesis-s19-coverage)，两套 S19 不能混用。

### 快速验证

使用 Linux、Python 3.12 和 CPU。以下命令在仓库根目录运行。单元测试无需下载书籍。README.md 只作为训练流程的短文本样例。

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.lock
python -m pip install --no-deps -e .
python -m unittest discover -s tests -v
genesis-train README.md --config configs/smoke.toml --out runs/demo
genesis-train README.md --config configs/smoke.toml --out runs/demo --resume
```

替换为自己的 UTF-8 语料，复制 [TOML 配置](configs/smoke.toml) 修改超参。可用 --seeds 42 43 覆盖种子。训练用前 90% 字符建词表并随机抽窗，逐字符随机分配一或两步，验证用尾部首批不重叠目标和固定一步。未知字符映射到编号零并计分。示例验证指标只用于检查流程，不与历史实验直接比较。

每个种子独立保存 metrics.csv、最佳模型 best.pt 和恢复文件 last.pt。每 interval 步验证并保存，patience 按连续未改善的验证次数计算，零表示关闭。使用 AdamW、余弦调度和梯度裁剪。恢复要求相同语料、种子与配置，已完成的种子不重复训练。请使用独立输出目录。CUDA 和 MPS 需另装适配硬件的 PyTorch，再用 --device cuda 或 --device mps。当前仅实测 CPU。

### 可选 CTM 模型

以下脚本下载 S3 固定提交的四个上游模块，核对原始实验清单后放入 runs/upstream。上游源码不随包分发。使用 PYTHONPATH 时请从仓库根目录运行。默认 GRU 环境会跳过 CTM 专项测试。

```bash
python tools/prepare_ctm.py
export PYTHONPATH="$PWD/runs/upstream"
python -m unittest discover -s tests -v
genesis-train README.md --config configs/ctm.toml --out runs/ctm-demo
```

## S41 千万参数 CTM 动态步数

[实验报告](experiments/s41/README.md) · [逐书指标](experiments/s41/summary.csv)

冻结 S40 时，动态决策优于同预算随机与交替策略，但所有加步方案均落后单步。

## S40 千万参数 CTM 完整遍历

[实验报告](experiments/s40/README.md) · [逐书结果](experiments/s40/summary-1258.csv) · [权重](experiments/s40/weights/)

同序训练 6,439,616 个目标后，CTM 与 GRU 的汉字命中率分别为 14.34% 和 15.02%。

## S39 百万至千万参数短程训练

[实验报告](experiments/s39/README.md) · [汇总](experiments/s39/summary.csv) · [配对区间](experiments/s39/paired.csv)

在 46,762 个有效训练目标下，两种架构均受益于扩容。千万参数 GRU 的汉字命中率比同档 CTM 高 0.97 个百分点。

## S38 匹配候选排名和概率

[实验报告](experiments/s38/README.md) · [逐对记录](experiments/s38/pairs.csv)

排名与概率配平后，完整模型在干扰组少犯错，也损失了正常收益。尚未看到内部状态带来稳定的额外收益。

## S37 上下文与候选修正

[实验报告](experiments/s37/README.md) · [汇总](experiments/s37/summary.csv)

加入 CTM 内部状态能减少部分干扰损失，但在两组干扰上均未超过概率与排名基线。

## S36 匹配建议覆盖率

[实验报告](experiments/s36/README.md) · [汇总](experiments/s36/summary.csv)

保持覆盖率和一致关系时，即使建议内容改变，S35 的逐段决定仍完全相同。

## S35 可学习的可信度评估器

[实验报告](experiments/s35/README.md) · [逐书结果](experiments/s35/by_book.csv)

按书留出验证发现，学习式评估器能拦截部分复制，但误拦了大量正常建议。保留规则基线。

## S34 按历史一致率校准报警

[实验报告](experiments/s34/README.md) · [逐书数据](experiments/s34/by_book.csv)

新片段上自适应规则更容易发现稀疏复制，但半数复制的报警仅来自一本书。

## S33 动态异常检测

[实验报告](experiments/s33/README.md) · [阈值分析](experiments/s33/sensitivity.csv)

过去两段的一致率可以发现持续完全复制，但在部分复制和稀疏记忆上存在漏报。

## S32 来源独立性与历史可信度

[实验报告](experiments/s32/README.md) · [分组结果](experiments/s32/summary.csv)

已知同源时去重能大幅减少重复建议造成的错误。来源中途改变行为时，历史评分仍会失效。

## S31 多轮修正与来源核验

[报告](experiments/s31/README.md) · [逐轮结果](experiments/s31/summary.csv) · [配对区间](experiments/s31/paired.csv)

补充历史记录后，原两书比第一轮多命中 60～65 个已知字符。一次性汇总相同证据得到完全相同的最终预测。不同编号重复提交同一错误建议仍会误导修正。

## S30 原则约束与 AI 反馈修正

[实验报告](experiments/s30/README.md) · [修正结果](experiments/s30/summary.csv) · [重复建议压力测试](experiments/s30/pressure.csv)

冻结 S24 CTM，用独立评价器和反馈策略决定是否采用记忆候选。相比直接混合，反馈策略将已知字符误改次数从 285 降至 112～121，但没有稳定超过评价器直接决策。

## S29 千万参数逐字混合步数训练

[报告](experiments/s29/README.md) · [对照结果](experiments/s29/summary.csv) · [权重](experiments/s29/weights/)

混合训练改善了步数切换时的稳定性。在 S19 片段上，一二交替命中 14.49% 的已知汉字，仍低于 S28 专门训练一步的 15.02%。同预算下收益预测未超过规则交替。

## S28 千万参数 GRU 完整训练

[实验报告](experiments/s28/README.md) · [结果](experiments/s28/summary.csv) · [10M 权重](experiments/s28/weights/)

完成 6,439,616 个目标的训练后，10M 在相同测试集上的已知汉字命中率为 15.02%，1M 为 12.43%。独立的记忆对照中，固定一步加分区记忆表现最好。

## S27 百万与千万参数 GRU 对照

[实验报告](experiments/s27/README.md) · [结果](experiments/s27/summary.csv) · [权重](experiments/s27/weights/)

训练相同的约 128 万个目标，已知汉字命中率从 8.44% 升至 12.23%，单线程推理耗时约为原来的 14.1 倍。10M 模型尚未完整遍历训练集。

## S26 有限外部记忆与延迟纠错

[实验报告](experiments/s26/README.md) · [按阶段结果](experiments/s26/summary.csv) · [配对区间](experiments/s26/paired.csv)

在冻结的 S24 模型上按书保留字符历史，较关闭记忆时 CTM 和 GRU 的已知汉字命中率分别提高 1.09 和 0.85 个百分点，主要来自《平妖传》。分区保护了旧记录，依赖已知来源。全部核验后恢复了无误写入的预测结果。

## S25 按预测不确定性分配额外计算

[实验报告](experiments/s25/README.md) · [配对结果](experiments/s25/paired.csv) · [计时](experiments/s25/timing.csv)

每段 64 个字符共享 32 次额外更新。按预测熵或首选概率在线分配，未稳定超过随机或规则交替。按熵分配相对随机分配使 CTM 和 GRU 的耗时分别增加 28% 和 40%。

## S24 逐字符随机分配计算步数

[实验报告](experiments/s24/README.md) · [结果](experiments/s24/pooled.csv) · [配对区间](experiments/s24/paired.csv)

与 S23 对齐语料和有效更新次数后，逐字符混合训练让 CTM 和 GRU 在随机切换时的汉字命中率分别提高 2.16 和 0.52 个百分点。固定一步时 CTM 下降 0.95 个百分点。步数由程序预先分配。

## S23 混合步数训练

[实验报告](experiments/s23/README.md) · [合并结果](experiments/s23/pooled.csv) · [推理计时](experiments/s23/timing.csv)

按批次混合一步与两步训练后，同一份权重在两种固定步数下的汉字命中率接近。逐字交替相对固定一步，CTM 低 3.33～3.44 个百分点，GRU 低 0.36～0.51 个百分点。

## S22 两步训练与两步推理

[实验报告](experiments/s22/README.md) · [两种预算的配对结果](experiments/s22/paired.csv) · [计时](experiments/s22/timing.csv)

使用相同语料时，两步 CTM 在 12,955 个汉字位置上比单步少命中 1 个，GRU 少命中 56 个。限制有效内部更新次数时，两步模型只能读一半字符，命中率分别低 0.72 和 2.18 个百分点。本轮使用种子 42。

## S21 单步训练后的推理步数对照

[实验报告](experiments/s21/README.md) · [覆盖率复核](experiments/s21/summary.csv) · [推理计时](experiments/s21/timing.csv)

在两种模型、两种初始化和两种采样方式下，给单步训练的模型额外输入零向量，将每字符更新次数增加到两次或四次，已知汉字首选命中率均从 11% 以上降至 0.70% 以下。多步训练的效果仍待验证。

## S20 神经模型的语料覆盖对照

[实验报告](experiments/s20/README.md) · [配对结果](experiments/s20/summary.csv)

按 S19 的窗口顺序各训练约 644 万个目标，完整遍历与有放回抽样的汉字首选命中率接近。完整遍历使 CTM 和 GRU 的已知字符 BPC 分别降低 0.021 和 0.028。结果来自一个训练种子。

## S19 同等训练量下的语料覆盖

[实验报告](experiments/s19/README.md) · [配对结果](experiments/s19/summary.csv)

五字前缀计数模型处理相同的 644 万个目标时，完整遍历比有放回抽样多覆盖约 237 万个位置。在《老残游记》和《平妖传》上，合并已知汉字命中率从 13.07% 提高到 13.82%。CTM 和 GRU 的对照见 S20。

## S18 基础训练量与上下文对照

[实验报告](experiments/s18/README.md) · [结果汇总](experiments/s18/summary.csv) · [训练曲线](experiments/s18/learning.png) · [生成样本](experiments/s18/samples.csv)

在两本测试书上，约 100 万参数的 CTM 从 128 步训练到 5,000 步，已知汉字命中率从 0.28% 增至 7.12%。同样训练 5,000 步，将状态重置间隔从 12 字符延长到 64 字符仅提高 0.17 个百分点。GRU 达到 8.31%，五字前缀计数达到 9.69%。本轮没有改变每字符内部计算步数。

## S17 自适应计算步数

[实验报告](experiments/s17/README.md) · [预测结果](experiments/s17/summary.csv) · [单线程计时](experiments/s17/timing-summary.csv) · [续写重复率](experiments/s17/repeat-summary.csv)

在混合步数 CTM 上，按预测收益分配计算没有稳定超过固定两步或随机分配。实测额外的提前读出与决策开销降低了单线程吞吐。

## S16 中文语料与多步训练

[实验报告](experiments/s16/README.md) · [结果汇总](experiments/s16/summary.csv) · [同窗口计数对照](experiments/s16/matched-summary.csv) · [续写](experiments/s16/samples.json)

用《西游记》前 80 回作训练池。固定训练字符数时，四步 CTM 的同书下一字符命中率从一步的 18.64% 升至 20.68%。固定循环次数时，四步降至 15.92%。跨作品未见稳定提升。

## S15 百万参数字符语言模型

[实验报告与复现](experiments/s15/README.md) · [按文档评分](experiments/s15/scores.csv) · [汉字复核](experiments/s15/chinese-summary.csv) · [续写样本](experiments/s15/samples.json)

CTM、CMM 和 Transformer 各训练两个种子。文档内历史缓存改善三种模型的字符预测，直接重复内部步数导致退化。小语料上字符计数对照的首选命中率最高。

## S14 陌生键检索与可逆记忆更新

[实验报告](experiments/s14/README.md) · [复测汇总](experiments/s14/holdout-summary.csv) · [配对比较](experiments/s14/holdout-paired.csv)

混合查询中，限制写入地址将即时错址改写率从 11.39% 降到 0.36%，即时覆盖率降到 70.58%。等待独立核验后重新寻址有利于稳定记录，事实快变时表现下降。

## S13 自适应记忆和架构审计

[实验报告](experiments/s13/README.md) · [新样本汇总](experiments/s13/fresh-summary.csv) · [S1–S13 架构审计](experiments/s13/ARCHITECTURE.md)

稳定库以累计投票领先，快变库以最新抽查领先。混合库中平票取新达到 76.11%，学习选择为 74.98%。下一步优先验证陌生键寻址和版本化更新的组合。

## S12 延迟抽查与记忆回滚

[实验报告](experiments/s12/README.md) · [复测汇总](experiments/s12/holdout-summary.csv) · [报警情况](experiments/s12/holdout-alarms.csv)

100 轮二值实验中，独立抽查有助于纠正反向反馈。固定事实下累计抽查投票优于报警反转加回滚。抽查和业务同步失真时，检测器无法识别故障。

## S11 历史反馈与记忆更新策略

[实验报告](experiments/s11/README.md) · [配对比较](experiments/s11/paired.csv) · [汇总](experiments/s11/summary.csv)

二值实验中，保留历史比每轮重置提高 5.98 个百分点，比四次滑动窗口高 0.49 个百分点。四分类及三跳查询尚未显示对一致表决的优势。校验与实际反馈可靠性相反时，准确率降到 30.25%。

## S10 持续校验与可逆写回

[实验报告](experiments/s10/README.md) · [复测结果](experiments/s10/holdout-summary.csv) · [逐轮记录](experiments/s10/holdout-rounds.csv)

冻结参数连续更新 12 轮。双路反馈同时反向时，复测中只采纳一致意见的准确率为 30.55%，分组回滚加暂停写入为 67.61%，保留旧值为 68.02%。

## S9 选择性复查和记忆写回

[实验结论](experiments/s9/README.md) · [实验协议](experiments/s9/METHODS.md) · [写回汇总](experiments/s9/writeback-summary.csv) · [追加复核](experiments/s9/controls-summary.csv)

在每库复查四分之一记录的预算下，标准组准确率从 67.81% 升至 78.12%。按低置信度排序也达到 77.96%。追加测试表明，反馈在校验后反向时，自动写回仍会损害记忆。

## S8 来源变化与旧答案重评

[结论](experiments/s8/README.md) · [评估协议](experiments/s8/METHODS.md) · [随机时点切换](experiments/s8/random-summary.csv)

使用 S7 地址投影和 CMM 可信度评分。随机切换后十六轮内，即时反馈下 CMM 为 85.70%，指数加权为 85.86%。无新反馈时保留旧信任记录会导致误判。

## S7 裁剪、陌生键与持续学习

[结论](experiments/s7/README.md) · [方法](experiments/s7/METHODS.md) · [联合测试](experiments/s7/combined-summary.csv)

五种子等回放预算下，学习型选题未超过随机回放。任务切换时加入干扰训练后，连续干扰下的新题全对率达到 89.71%。陌生键寻址和选择性保留使用独立模块，尚未并入联合模型。

## S6 联合记忆与干扰

[实验结果](experiments/s6/README.md) · [复现方法](experiments/s6/METHODS.md) · [逐种子数据](experiments/s6/scores.csv) · [追加复核](experiments/s6/confirmation.csv)

CMM 与八槽模块联合训练，主测试四键全对率为 84.06%。另做重复干扰训练后，在剩余 60 种排列上的压力测试全对率从 10.44% 升至 83.96%。任务切换与回放独立测试。

## S5 延迟、检索与回放

[实验结果](experiments/s5/README.md) · [复现协议](experiments/s5/METHODS.md) · [汇总数据](experiments/s5/summary.csv)

加入旧题回放后，原复制任务全对率达到 99.84%，CMM 平衡题检索为 55.73%。独立四槽记忆的全组合对照达到 92.50% 单键准确率，尚未与 CMM 联合训练。

## S4 记忆与长度泛化

[结果与决策](experiments/s4/README.md) · [复现方法](experiments/s4/METHODS.md) · [训练稳定性复核](experiments/s4/controls.csv)

将种子数扩至五个，加入参数量相近的 CTM。CMM 在 512 位奇偶性上平均全对率为 44.30%，不同种子间差异很大。检索未超过多数值基线。

## S3 记忆与读出实验

[结果与复现](experiments/s3/README.md) · [汇总](experiments/s3/summary.csv) · [逐位置诊断](experiments/s3/positions.csv)

比较 CTM、完整 CMM 与关闭长期记忆槽的 CMM，分开评估整题输入与顺序输入。

## S2 独立训练对照

[实验结论与复现方法](experiments/s2/README.md) · [10 组汇总](experiments/s2/summary.csv) · [90 条读出记录](experiments/s2/scores.csv) · [CTM、CMM 与第三方项目核对](experiments/s2/REUSE.md)

在三个种子下分别训练 8、16、32 步的 CTM 和 LSTM，使用单独划分的测试集，同时比较相同更新次数与相同累计内部步数。

## S1 与 S1.1

在 [S1 基线](experiments/s1/README.md) 中，CTM 和 LSTM 均按 8 个内部步训练。随后[固定六组权重](experiments/s1/实验说明.md)，在同一批 2,048 条留出序列上把推理延长到 32 步。下表为三个种子的平均逐位准确率。

| 模型 | 第 8 步 | 第 16 步 | 第 32 步 |
|---|---:|---:|---:|
| CTM | 69.43% | 58.74% | 55.52% |
| LSTM | 65.89% | 61.15% | 59.99% |

两组模型末四位的准确率均接近随机猜测。直接延长推理没有改善完整序列的求解表现。这项试验没有测试语言能力或递归自我改进。

## 复核

使用 Linux 与 Python 3.12，按 [环境说明](experiments/s1/README.md) 安装依赖。在仓库根目录执行以下命令。

```bash
cd experiments/s1
sha256sum -c SHA256SUMS
sha256sum -c SHA256SUMS.depth
python verify.py
python depth.py
```

[逐步结果](experiments/s1/depth.csv)共 192 行。复跑会重写该 CSV。

项目原创代码沿用根目录 MIT 许可证。[上游代码](experiments/s1/upstream/)保留其 [Apache 2.0 许可证](experiments/s1/upstream/LICENSE)。
