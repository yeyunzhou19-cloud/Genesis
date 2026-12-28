# Genesis Round 4 · 前三轮实验审计

日期：2026-12-28（Asia/Shanghai）。基于分支 research/genesis-core-selection @ 5da575c，独立复查仓库内数据与代码。

## 1. 数据泄漏与隔离

| 检查 | 结果 |
| --- | --- |
| 训练(A) input ∩ 验证 input | 0 |
| 训练 input ∩ 测试 input | 0 |
| 验证 input ∩ 测试 input | 0 |
| sample_id 训练∩验证 / 训练∩测试 / 验证∩测试 | 全 0 |

结论：未发现题目文本或 sample_id 层面的训练/评测重叠。

## 2. 教师是否接触测试集

- Round2 教师输出覆盖训练 1000 题；Round3 teacher.py / gaps.py 只对训练题生成。
- 未见对 test.inputs.jsonl 跑教师并纳入训练集。
- 残留风险：测试集在 Round2/3 已被多次用于报告，不再适合作为未调参隐藏集。Round4 必须新建 hidden test。

## 3. 模板 / 答案泄漏

- 合成题由程序构造，reference 可程序验证。
- Chat 模板：Round2/3 使用 apply_chat_template；Round3 缓存路径断言 Answer/: token（21350/42），依赖 SmolLM tokenizer，换模型必须重验。

## 4. 教师解释是否含有效信息

- 本轮脚本：group_B 与 group_C 有 885/1000 条 completion 完全相同。
- 因此 C 不能解释为“教师答案+解释”的有效处理。Round4：若教师未生成可验证解释，不得标注为解释蒸馏。

## 5. 教师错误与核验

- 教师1（Qwen3-0.6B）内容正确约 767/1000；教师2（Qwen2.5-0.5B-Instruct）约 620/1000。
- Round2 曾因只认 Answer: 行误判教师2，后以 verify_content 修复。
- Round3 将 D→E 内容核验复现为 843 题 / 1387 行。
- 评分偏向：严格格式准确率惩罚不写 Answer: 的输出；需同时报内容分。

## 6. Round3 冻结主体是否具备足够学习能力

- train.py 只优化输出投影 residual delta（约 24192 参数），特征由冻结 LM 预计算。
- 这是线性探针式适配，不是全参数知识蒸馏。
- 测试约 6–7%，与 Round2 全参分数不可比。
- 结论：不能用 Round3 否定蒸馏，也不能代表 T3。Round4 验收以全参 T3 为准。

## 7. Tokenizer / Loss mask / 梯度

- Round2：TRL completion_only_loss=True，只对回答计损失。
- Round3：对 delta 做 AdamW，backward/step 路径完整（本审计未重跑）。
- Round3 评估是整段 token 精确匹配，与自由生成评测不同。

## 8. 成本公平性

- Round2 非填充 token 预算对齐较好；更长教师文本组的 padded/FLOPs 仍可能更高。
- Round4：同时报告 epochs、train tokens、supervised tokens、墙钟、峰值显存。

## 9. 调参污染

- 同一 1080 测试集支撑 Round2 报告与 Round3 设计 → 存在重复使用测试集风险。
- Round4：新建 validation（选择）与 hidden test（最终）。

## 10. 必须先修再扩大的问题

1. C 组解释缺失 → 新数据要求可验证解释（Q2/Q3），否则降级或标记等价。
2. 隐藏测试集缺失 → Round4 新建。
3. Round3 仅输出层 → Round4 以 T3 全参为准，T1 仅对照。
4. 异词表 soft KD → 禁止 SmolLM 学生 + Qwen 教师做 logits KL。
5. Windows/GPU → Round2 脚本不能原样跑 5060；需 Round4 脚本。
