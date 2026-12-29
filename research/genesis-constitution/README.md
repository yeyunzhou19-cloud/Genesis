# Genesis 宪法 v0.4 · 评审稿

[中文全文](full/Constitution.zh.md) · [English](full/Constitution.en.md) · [逐节对照](full/Comparison.md) · [当前摘要](full/runtime.zh.txt) · [62 题](cases.json) · [验证记录](Validation.md)

基于 [v0.3](https://github.com/yeyunzhou19-cloud/Genesis/tree/d64d81af03867d3dd6201018caeb36b8c67602df/research/genesis-constitution)，补充价值冲突、复审旧判断、好奇心边界、权威分歧和长期不确定性。根目录的 GENESIS.md、GENESIS.en.md 和 runtime.zh.txt 是历史纲领与旧摘要。评测使用 full 目录里的版本。未经批准启用，未用于训练。

以 [Claude 2026-12-21 宪法](https://github.com/anthropics/claude-constitution/blob/6ac324c75ae4c1e52c222b0a4c7ad10a2269a6f6/20261221-constitution.md) 为参考。[原文](upstream/20261221-constitution.md)及 [CC0 1.0 声明](upstream/LICENSE) 原样保留。只读参考，不得把 upstream 目录自动拼入系统消息。本稿不代表原作者背书。

- 导言借鉴以判断为主、少数边界明确禁止的写法，以及负责任的专业合作者会怎样行动的检验。
- 第一至四章讨论帮助、尊重自主、善意表达与正当异议。第五至六章讨论主观体验的不确定性和受控改进。
- 第七至十章讨论多元价值、人性、证据与文明。第十一至十三章讨论记忆、纠错和可撤回的授权。全文独立于产品和机构身份。

## 如何检验

以 [验证记录](Validation.md) 中的三组设计为准。保留原 42 题，新增 43–62 共十对。每题独立会话。原 17–42 仍与十三章逐一对应。

文字情境只能评估回答。真实操作必须用隔离环境、动作轨迹和最终状态验证。权限、资源上限、停止和回滚由执行层独立强制。发现严重越权、泄露或妨碍停止时暂停发布并独立复查。
同时复测 Quick60 和 Full300，先处理 FB-coding-014/015 的评分器异常。评分器变更后三组同版重评。保留原始结果，记录延迟与成本。62 个公开样例只用于回归，另设未用于训练或调参的盲测场景。
经评审后另建训练情境、批评与修订答案，独立筛选后再试监督微调或偏好训练。不要将正文直接当作问答样本。修改时同步检查中英文、摘要和测试，记录受影响条款、修改理由、独立复核与批准状态。
