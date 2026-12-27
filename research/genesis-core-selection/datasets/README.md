# Genesis Distillation Dataset（阶段 1，工程对照）

## 内容

- `build_tasks.py`：程序化生成任务，固定种子 20261228。
- `train.inputs.jsonl`（1,000 条）、`validation.inputs.jsonl`（150 条）、`test.inputs.jsonl`（195 条）：输入与程序算出的参考答案。
- `teacher_qwen3_0.6b/`：小教师 Qwen3-0.6B 对训练集和验证集的输出，以及程序核对结果。
- `run_teacher.py`：教师生成脚本。
- `schema.md`：字段说明。

## 任务类别

| 类别 | 训练 / 验证 | 测试（未见变化） |
| --- | --- | --- |
| math_word_add | 加数范围 10–499（训练）、500–699（验证） | 加数范围 700–999 |
| math_word_mul | 乘数 3–19（训练）；验证时第一个乘数 20–24 | 第一个乘数 25–39 |
| logic_ordering | 3 个人的高矮关系；验证集问“第二高” | 4 个人的高矮关系 |
| code_output | `print(x op y)`；验证为 `print(x * y - x)` | 循环累加 `s += i * k` |
| instruction_format | 颜色词列表倒序 | 形状词列表倒序 |

测试集 code_output 只有 35 条，因为循环累加的不同题目数量有限，去重后不足 40 条。

## 隔离与泄漏检查

`build_summary.json` 记录了三个划分之间按规范化输入计算的完全重复数：train&validation 0，test&train 0，test&validation 0。
各划分使用不相交的数值范围或不同的模板，所以测试题不会出现在训练中。这些是自构造的简单任务，不来自公开基准，因此不涉及公开基准污染；但它们也不能代表通用能力。

## 教师与验证

教师是 Qwen3-0.6B（Apache 2.0），只保留它可见的最终回答。每条教师输出都由 `evaluation/verify.py` 按参考答案程序化核对，结果写入 verification_result。
训练时只使用核对为 correct 的教师输出（767 条）。教师之间的冲突处理：本次只有一个小教师，没有出现多教师冲突。规则已写在 schema.md 中。

## 许可

任务由本项目程序生成，标为 CC0-1.0（自构造）。教师输出遵循 Qwen3-0.6B 的 Apache 2.0 许可。
