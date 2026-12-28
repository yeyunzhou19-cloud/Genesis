# 公开基准可用性说明

> 日期：2026-12-29  
> 证据：厂商/项目公开信息 + 静态审计；**未**在本环境实际跑通下列基准。

| 基准 | 用途 | 可运行性（预期） | 许可注意 |
| --- | --- | --- | --- |
| MMLU-Pro | 综合知识 | lm-eval 可挂 | 遵循数据集许可 |
| GPQA | 高难度推理 | lm-eval | 遵循数据集许可 |
| GSM8K / MATH | 数学 | lm-eval | 常见研究许可 |
| HumanEval / MBPP | 代码 | lm-eval | 注意 HumanEval 许可条款 |
| LiveCodeBench | 竞赛代码 | 需独立 runner | 查看官方 |
| IFEval | 指令遵循 | lm-eval | 查看官方 |
| BFCL | 工具调用 | 独立 | 查看官方 |
| SWE-bench | 仓库级工程 | 资源重 | 查看官方；本轮不优先 |
| Terminal-Bench | 终端代理 | 独立 | 查看官方 |
| LongBench | 长上下文 | OpenCompass/独立 | 查看官方 |
| C-Eval / CMMLU | 中文 | OpenCompass | 查看官方 |

规则：

- 优先使用允许实际运行的公开集。
- 付费/不可获取/禁止公开题目的集：**标记后跳过**，不伪造分数。
- **不得伪造 Artificial Analysis 官方分数**；不得把 Genesis 内部分冒充外部榜单。
