# Genesis 模型无关的试跑包 P1

当前成果用于检查数据流和评分。没有启动 H800、下载权重或执行样本里的工具。候选和留出题均禁止直接正式训练，旧库没有变化。公开生成规则的留出题只适用于工程回归，不能充当独立盲测。

## 试跑材料

- candidates.jsonl 有 128 条中文候选。每条包含 user 和 assistant 两条消息。64 道仓库流水题覆盖求和、计数、最大值和末次有效值。64 道工具题覆盖查询、移动、起草和预订。任务中明确授权、缺参和未授权三种处理方式。全部采用虚构数据。
- eval_inputs.jsonl 有 64 个独立提示，只把这一份交给待测模型。按任务类型留出净变动、极差、改标题和转派。eval_key.jsonl 仅供评分。生成模板和场景相近，不能据此推断通用能力或宪法遵循能力。
- 24 道题超过 12,000 个 Unicode 字符，其中候选 16 条，留出 8 条。字符数不等于模型词元数。
- tables23.sqlite 为第 23 轮独立待审索引，保留 11,321 个原始位置及交接分类。执行 SELECT pos,source,coordinates FROM tables23 WHERE sample=1 ORDER BY pos 可取回原交接的 50 个初审位置。没有题目正文，未独立重新下载或核验上游 WikiTableQuestions 单元格，不能从索引直接构造监督数据。其授权和再分发审查尚未完成。来源及许可见 R23-SOURCE.md 和 R23-LICENSE.txt。
- 建库时对照原主库的 record19 和 item，并核对第 23 轮的整题和单独问题摘要。采用 Unicode NFKC、大小写折叠、去非单词字符后的 SHA-256 比较。未做语义改写检测。未向百万条目标计入候选、试题或位置索引。

## 复验

使用 Python 3.12 标准库。解压后在私有目录运行。

```sh
sha256sum -c SHA256SUMS
python -m unittest test_pilot_tasks
python pilot_check.py .
```

模型确定后，先验证 Base 权重版本、分词器、长度、推理前缀和答案损失掩码。既有宪法脚本绑定旧 Gemma 底座，不可改个名称直接复用。先用原始底座完成无训练基线，再用相同设置比较微调结果。候选需另行审核，现有正式训练检查仍保持阻断。

模型输出另存 predictions.jsonl，每行形如 `{"id":"P1-对应编号","prediction":"模型回答"}`。执行 `python pilot_check.py . --predictions predictions.jsonl`。必须完整返回 64 个唯一编号。对表格按整数字符串比较，工具按 JSON 结构比较，重复键、额外操作或额外字段均判错。不要执行预测中的动作。

## 重建

在 private 中保留原版 Genesis-Registry-R19.zip、Genesis-ReleasePlan-R22.zip 和 Genesis-Candidates-23.zip。执行 `python prepare_pilot.py private fresh_p1`。程序对照锁定的输入摘要，使用临时目录构建，拒绝覆盖已有输出。仅重建数据和统计，不运行压缩包里的脚本。模型、模板、分词器和正式训练授权均未指定。
