# Genesis 工程审计 H0

审计基线 [yeyunzhou19-cloud/Genesis](https://github.com/yeyunzhou19-cloud/Genesis) 的 research/genesis-v0.1，b60f8a46ef024b5da20bda5142744c62c3afaf5a。远端 HEAD 指向 main 的 2a5d5e2；切分支前 24 个远端头见 [branches.tsv](../../experiments/h0/branches.tsv)。独立 S19 分支不能与当前 S19 合并计分。历史节点 S39 445c96a、S40 352f2d7、S41 b60f8a4。只在 feat/genesis-hybrid-h0 和后续新分支开发，未接入 LQT。

## 核验边界

[逐阶段清单](../../experiments/h0/inventory.csv) 给出每阶段报告路径、脚本和结果索引。python -m experiments.h0.audit 逐目录检查 S1–S41 主 SHA256SUMS，41 组 1,700 条通过，见 checks.txt。校验文件完整性不等于重新训练或复现所有论文结论。PYTHONPATH=runs/upstream python -m unittest discover -s tests 对已提交版本 44 通过，0 失败。使用 requirements.lock、Python 3.12、torch 2.7.1+cpu、numpy 2.3.5。tools/prepare_ctm.py 配合 experiments/s3/deps.sha256 准备上游，未打包进 genesis。

- experiments/s1–s2 的 README、depth.csv 等研究奇偶性与步数。s1/upstream 保留原项目许可证，s1/README.md 记录原始提交。s3–s7 的 README 与清单内脚本研究记忆、长度泛化和遗忘。s8–s14 研究反馈、抽查与可逆写回。合成任务不能作为语言理解分数。
- experiments/s15–s18 从字符建模进入中文与上下文对照。s19–s25 的 README、s24/gru.csv、s25/study25.py 覆盖语料遍历、固定/混合调度与在线决策。s26 为外部记忆。s27–s29 进入千万参数 GRU，s28/summary.csv 单步 15.021%，s29/summary.csv 混合训练交替 14.489%。
- experiments/s30–s38 是审阅和干预对照，参见 s32/summary.csv、s35/summary.csv、s38/pairs.csv。来源重复、覆盖率、候选排名可造成捷径，不能把受控修正当作通用 Verifier 或 RSI。s39/summary.csv 为短程实验，测试窗口异于 S40。
- s40/summary-250.csv、summary-1258.csv 同一 12,955 个已知汉字位置，CTM 11.36% 到 14.34%，最终 BPC 6.429。GRU 15.02%，BPC 6.348。s40/paired-1258.csv 的 CTM 减 GRU 为 −0.679 个百分点，片段区间 [−1.118,−0.247]。仅单初始化。同序训练的 50 批均值曲线见 [curve.csv](../../experiments/h0/curve.csv)，1–50 到 1201–1250 批 CTM 5.628→3.976，GRU 5.468→3.900。训练交叉熵含未知字，不能与已知字符 BPC 直接比较。
- s41/summary.csv 冻结权重后双步 0.224%，动态 5.851%，不能认为更多计算自然提升能力。S42 未完成。初检 46 项中 44 通过，test_s42 的 test_trace 和 test_replay 因缺少最终日志与评估文件报错。中止于最近完整检查点 750/1258，3,839,696 个目标，5,759,772 次有效更新。保存于 runs/s42 和 /workspace/shared/S42，未提交变更保存在本地 stash 262c3b3，见 experiments/h0/s42-partial.csv、paused.sha256。单独恢复需在独立工作树还原 stash 中的未跟踪文件、复制 runs/s42，再运行 PYTHONPATH=runs/upstream python -m experiments.s42.train --resume。未将未完成实验纳入已通过数。

## 工程判断

|分类|证据与处理|
|---|---|
|可以直接复用|src/genesis/training.py 的 checkpoint 临时文件原子替换，evaluation.py 的 save，experiments/s28/scale.py 的 books、corpus、stream 校验语料摘要和顺序，s40/evaluate.py 的配对统计。|
|需要适配|src/genesis/models.py 的 CharacterModel、GRU、CTM 使用 forward(x,ticks)、initial、step。CTM 引入 runs/upstream/models/cells/ctm.py 的 ContinuousThoughtMachine，SynapseMLP、四帧 STM、SuperLinear、GLU、Synchronizer 组合，状态是五元组，不能当 KV。嵌入与输出独立。src/genesis/policies.py 的 route 依赖此接口。|
|需要重构|training.py 的 train 硬编码两类模型，字符集由前 90% 文本排序产生，随机一二步训练，验证仅首批且走单步。AdamW、余弦调度、best/last 与 RNG 恢复可借鉴。s40/train.py 使用固定学习率和 25 批存档。不同切分与词表会使比较失真，H1 统一配置、签名及日志，保留原入口。|
|暂时冻结|s1–s41 权重、S42 训练、src/genesis/memory.py 的 Memory 和 blend、revision.py 的 propose 与 decide、trust.py、context_gate.py。反馈和外部记忆不进入首个 Transformer 基线。|
|尚未验证|长程推理、生成问答、跨语言与商用数据授权。experiments/s18/prepare.py 与 s19/prepare.py 取 Gutenberg 文本；sources.sha256 验证字节，授权须逐书按使用地区核实。无子词分词器。s28/scale.py 使用训练书前 1999 高频字符及 0 未知，排除 23950、25327、24032；末段 −100 是训练填充。不能把汉字首选率当作通用能力。|

依赖与边界另见根目录 THIRD_PARTY_NOTICES.md。源码和结果均不包含新语料副本。阶段提交由分支 git log 与 experiments/h0/branches.tsv 回查，避免自引用提交哈希。

## 独立环境复核

H0 首次审计提交 07423a6 的直接父提交与远端 research/genesis-v0.1 均为 b60f8a4。无 AGENTS.md，开始时工作树干净，H1 尚不存在。以下在 Linux CPU、Python 3.12.14 的新环境运行。完整日志见 experiments/h0/ 下 tests.log、tests-ctm.log、smoke.log、smoke-{42,43}.csv、environment.txt。未引入独立 S19 分支。

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.lock
python -m pip install --no-deps -e .
python -m unittest discover -s tests -v
genesis-train README.md --config configs/smoke.toml --out runs/h0-smoke
genesis-train README.md --config configs/smoke.toml --out runs/h0-smoke --resume
python tools/prepare_ctm.py
PYTHONPATH=runs/upstream python -m unittest discover -s tests -v
```

默认环境 37 通过、3 错误、4 跳过。test_s40、test_s41、test_scaling 的三个用例直接依赖未加入路径的 models.cells，Core 已对可选后端设置跳过。按 CI 添加上游路径后 44 通过、0 失败、0 跳过。README 流程验证末次损失为 5.3841 和 5.5013。已完成运行的恢复未改变任何 best/last 文件摘要，不能代替中途续训测试。修改前另存原版 Config(width=12,length=6,batch=4,steps=5,interval=1)，文本“天地玄黄宇宙洪荒”重复 50 次、种子 42、单线程，分别在 4 和 5 步保存（legacy.sha256）。H1 用前者实续一步对照后者。未提交权重。
