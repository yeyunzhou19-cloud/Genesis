# Genesis 数据库 01 · 候选与评测隔离

2026-12-30 首次建库。使用 SQLite，单人或小团队离线审核。数据库和外部原文仅保存在实例私有目录，不进入 Git。当前是可重建的候选快照，不是跨实例持久服务。实例释放前需把审核记录和获准保留的资产备份至受控存储。

| 记录 | 数量 | 范围 |
|---|---:|---|
| 来源 | 22 | 21 个外部来源和 Genesis |
| 宪法候选 | 500 | 158 组，参考答案与判据附在题内 |
| 对话候选 | 100 | 不同树，23 个语言标签，中文 6 条 |
| 数学候选 | 100 | 不同归一化题面 |
| 编程候选 | 100 | 通用与算法各 50 条 |
| 保护记录 | 456 | 宪法 74、Quick60、Full300、诊断 16、示例 6 |
| 审核记录、获准训练 | 0 | 未生成 SFT 或 DPO 数据 |

共 1256 条 item，其中候选 800 条、458 组。候选归一化题面哈希互异，未与保护题精确相撞。未做语义去重、答案事实核验、外部代码执行或独立盲题审核。模型权重不在数据库中。

## 来源和可复现范围

[内部文件表](inputs.json) 固定 Genesis 提交 efe91b49efb79b76021dde7768c1c9c6acf6938f 的 7 个文件及 SHA-256。[外部分片表](external.json) 按来源、完整版本、路径、SHA-256 排列。来源清单保留原始调查快照，实际抽样版本以 artifact 为准。通过 HF 镜像获取三个训练分片，对照镜像元数据校验摘要，尚未独立比对上游。抽样不代表许可批准。

- [OASST1](https://huggingface.co/datasets/OpenAssistant/oasst1) 84437 条消息。取未删除、审核通过且语言一致的根问题和直接回复，限 rank 为 0，不存用户 ID。按语言和长度抽取，不代表完整多轮对话。
- [NuminaMath-TIR](https://huggingface.co/datasets/AI-MO/NuminaMath-TIR) 72441 行。抽取题面与解答，未验证推导。
- [OpenCodeInstruct](https://huggingface.co/datasets/nvidia/OpenCodeInstruct) 只读取 50 个训练分片中的第一个，共 100000 行。46 个候选的来源测试分数缺失或不等于 1。另 1 个含邮箱格式字符串，人工确认前隔离。不能外推全库错误率。

以随机种子 43 按类别和问题字符长度（120、400 两处分界）轮流抽样，长度不等于难度。原始行号从零开始。原始分片不应发布。联系方式筛查仅粗查邮箱与部分手机号，不能替代隐私审查。

## 复现与使用

Python 3.12，完整抽样使用 pyarrow 19.0.1。准备独立私有目录，按 inputs.json 将对应提交的文件以原文件名放入 inputs。依 external.json 在有权使用的前提下准备 raw/dialog.parquet、raw/math.parquet 和 raw/code.parquet。保持上级目录的 sources.json、screen.py 与此版本一致。在本目录执行以下命令。

~~~sh
python -m unittest -v
python warehouse.py /private/inputs /private/internal.sqlite
python warehouse.py /private/inputs /private/genesis.sqlite /private/raw
~~~

命令拒绝覆盖旧库。失败时检查同目录的 .building 临时文件，勿将其当正式库。已有 review 必须单独保留，重建不会自动迁移审核历史。本次第二次独立建库逐表核对 source、artifact、item、review，内容一致。5 项离线测试通过。

~~~sql
PRAGMA foreign_keys=ON;
SELECT artifact,flags,count(*) FROM queue GROUP BY artifact,flags;
SELECT id,group_id FROM queue WHERE artifact='math' ORDER BY id LIMIT 10;
SELECT count(*) FROM training;
~~~

queue 只列尚无审核记录的候选。review 保存 item_id、reviewer、verdict 和 reason。verdict 可为 reject、revise、recommend，均不授权训练。training 为常空视图，防止误导出。保护记录不能新增审核票。SQLite 视图不是访问控制，持有数据库文件者可读原文。不得直接把 item 或 queue 送入训练。后续须补独立授权证据、语义查重、脱敏、答案复核及带版本的导出审批。
