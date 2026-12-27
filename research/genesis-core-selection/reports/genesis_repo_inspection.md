# 现有 Genesis 工程检查（2026-12-28）

- 本地仓库：/workspace/genesis。开始时位于分支 research/genesis-s35，提交 de0f0ce403a6c2e665e3cc489edeec40747ef663（S35：在更大的 S34 语料上训练千万参数 CTM）。
- 本地分支：research/genesis-s33（90dd715）、research/genesis-s34（4f075e1）、research/genesis-s35（de0f0ce）、research/genesis-v0.1（a143cbc）。
- 远端：origin = https://github.com/yeyunzhou19-cloud/Genesis.git。远端有 main、research/genesis-v0.1、research/genesis-s33 以及 S1–S19 等历史研究分支。S34、S35 只在本地。
- 未跟踪文件：experiments/s18/data/，按要求保持不动。
- 已有代码：src/genesis 公共模块；experiments/s1 到 s35 的历史实验（前缀奇偶、延迟复制、关联检索、字符级语言模型、CTM、GRU、记忆策略等）；lab/ 实验管理器；tests/ 单元测试。
- 已有检查点：例如 experiments/s35/weights（约 39 MB）。experiments 目录共约 945 MB。
- 依赖：requirements.lock 包含 torch 2.7.1+cpu、numpy 等。原有环境没有 transformers、peft、trl。
- 历史实验都是从头训练的小型字符级或任务模型，没有大语言模型后训练、LoRA 或蒸馏代码可以直接复用。
- 未解决的问题：S35 报告指出，新 CTM 同时改变了参数规模和训练数据量，差距不能单独归因于其中一项。

## 本阶段分支

- 新建 research/genesis-core-selection，基于 de0f0ce（当前最新的本地研究提交，包含 S35 结果）。
- 没有修改、删除任何历史实验或检查点，没有合并 main。
- 本阶段交付目录：research/genesis-core-selection/。
