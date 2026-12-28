# DATA_MANIFEST

更新：2026-12-29

## 评测集（禁止训练）

| 集 | 路径 | 用途 |
| --- | --- | --- |
| Quick60 | `benchmarks/quick60/quick60.json` | 选型/基线快测 |
| Full300 | `benchmarks/full300/full300.json` | 完整机评+部分 rubric |

## 训练数据

- 本路线尚未建立 120B 训练集。
- 可复用既有数据工程与 Stage1/Round4 流水线经验；**教师数据不默认优于标准答案**（见 stage1_results.md）。
- 不用封闭 OpenAI API / Claude 输出做蒸馏训练。

## 分类规划（待建）

General Knowledge / Reasoning / Mathematics / Coding / Planning / Decision Making / Chinese / Tool Calling / Error Correction / Long Context / Instruction Following
