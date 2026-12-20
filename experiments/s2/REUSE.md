# Genesis 复用核对

## S2 的实现边界

S2 继续使用 [S1 固定的 SakanaAI CTM 源码](../s1/upstream)，对应 [4a6c9c3](https://github.com/SakanaAI/continuous-thought-machines/tree/4a6c9c3a7fb5dc4bca6381cc7883a3b9252c6466)。训练入口通过 tasks/parity/utils.py 构建 models/ctm.py 和 models/lstm.py 的模型，复用 models/modules.py 与 utils/losses.py。直接生成全部 16 位序列，确保两个模型和三个深度共享同一划分。没有导入其他仓库的代码或权重。

## 优先核验 CMM

SakanaAI 的 [CMM 论文](https://arxiv.org/abs/2610.07907) 在 CTM 的神经元时序计算基础上，引入短期、长期两组记忆状态和联合读写。先测试原生 CMM，避免给 CTM 叠加两套重复的神经元处理模块。这里的长期记忆是循环状态，不能据此推断它能跨会话记住经历或自主改进权重。

| 已核对的文件 | 用途 |
|---|---|
| [models/cells/cmm.py](https://github.com/SakanaAI/continuous-memory-machines/blob/2bdb6a4d9720aa5014cdb13fc9edcea701952fc7/models/cells/cmm.py) | MemoryUpdater.forward(stm, ltm) 联合更新两组记忆。ContinuousMemoryMachine 和 CrossAttentionContinuousMemoryMachine 提供不同的输入路径。 |
| [models/cells/ctm.py](https://github.com/SakanaAI/continuous-memory-machines/blob/2bdb6a4d9720aa5014cdb13fc9edcea701952fc7/models/cells/ctm.py) | CMM 直接引用 Synchronizer、SuperLinear、Squeeze、construct_synapse。做消融时保留共同部件。 |
| [tasks/recall/parity.py](https://github.com/SakanaAI/continuous-memory-machines/blob/2bdb6a4d9720aa5014cdb13fc9edcea701952fc7/tasks/recall/parity.py) | 官方输入是二进制流加查询标记，标签是一个奇偶位。Genesis 输入为 ±1，标签是 16 个前缀的奇偶位。 |
| [scripts/algorithmic/parity/cmm.sh](https://github.com/SakanaAI/continuous-memory-machines/blob/2bdb6a4d9720aa5014cdb13fc9edcea701952fc7/scripts/algorithmic/parity/cmm.sh) | 官方脚本设置 1 到 40 的训练长度、4 个长时记忆槽、1 层记忆 Transformer、更新门和 60,000 参数上限。命令行覆盖 conf/model/CMM.yaml。 |

**建议的独立实验**。先在 CMM 仓库同一数据接口下比较 CTM、CMM 和禁用长期记忆读写的 CMM。随后统一到 S2 的整段输入、逐前缀输出，保留相同的测评样本、更新次数和读出方式。每个样本独立重置记忆。单独报告参数量和耗时，防止把更宽网络的收益归给记忆。不要将逐位顺序输入的版本与 S2 直接排名。移植前核实对应版本许可。

## 第三方项目

- [NanoCTM 的 nanochat/gpt.py](https://github.com/rotkonetworks/nanoctm/blob/dd3be13644cc50dab755b01ac102c409080fddbb/nanochat/gpt.py) 有 CTMBlock 与 CTMCache，可在语言实验阶段检查循环状态和缓存隔离。没有复跑其训练。
- [CTM Lab 的 src/ctm_lab/viz/sync.py](https://github.com/ywpkwon/continuous-thought-machines-lab/blob/02d62afcb81b0b9ac48f2a0f8012fe5266b03e40/src/ctm_lab/viz/sync.py) 提供 compute_mean_sync_by_task 和 compute_delta。可以借鉴其统计方法，比较不同内部步的同步模式，不能直接将同步强度解释为推理正确率。
- [CTM-Text 的项目说明](https://github.com/R-STEFFES/CTM-Text/blob/d9b3b04c3f059a0684ef6e0c4ef42183f434c594/README.md) 提到的 08_web_chat.py 在该版本根目录未核实到。暂不依赖其接口或能力声明。

元学习、持续学习、可塑性和自适应停止都需要单独的评测。S2 的固定权重读出没有测试这些能力。
