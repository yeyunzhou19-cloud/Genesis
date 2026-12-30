# Genesis 私有数据登记库 v1

覆盖至数据筛选第 18 轮。代码后缀 19 指本次数据库迁移，后续筛选批次需要另行交接。适用单人或单写入任务、离线快照。不要将数据库、原文、私人审核意见或交接包推到 Git，勿在网吧解压。仓库只保存脚本、说明和汇总数字。

## 内容和边界

| 表或视图 | 用途 |
| --- | --- |
| item | 保留 3,840 个旧候选和 456 条保护记录，避免与下列地址相加 |
| batch19 / file19 | 批次、来源、版本、分区、原文件位置及 SHA-256 |
| record19 / inventory19 | 24 个分片的 1,497,708 个行位置，以分片和从 0 开始的行号定位。只登记被交接的行 |
| overview19 | 按批次、分片、状态、信号聚合 |
| existing19 / evidence19 | 将优先级、程序测试和抽样标记关联至原记录，保留原审核包以查看完整过程 |
| note19 | 每人每条可写一次意见。意见不会放开训练权限 |

原始发布版含 642,737 条 pending 可进入审核，770,391 条 hold 受来源或分区限制，84,576 条 open 为未结束对话，4 条 conflict 为额外发现的哈希冲突。状态互斥。来源限制保留，包括 3,368 条 GSM8K 和 5,341 条分区不明的长文。所有新地址 train_allowed 为 0，原 training 视图为空。统计不代表独立题数、许可结论或训练质量。

## 使用快照

在私有 Linux 目录执行，实测 Python 3.12.16，SQLite 由 Python 提供。状态、审核、JSONL 交接只需标准库。回读 Parquet 和重建需 pyarrow 25.0.1。使用支持硬链接的本地磁盘。原始大文件单独保存，查看索引无需下载原始包。以下命令从发布包解压目录运行。

```sh
umask 077
sha256sum -c SHA256SUMS
python -m unittest -v test_registry19
python registry19.py genesis19.sqlite verify
python registry19.py genesis19.sqlite list --alias wcall --limit 10
python registry19.py genesis19.sqlite locate wcall 5658
# 将 locate 返回的 archive 放入 private/ 目录再读原文
python registry19.py genesis19.sqlite read wcall 5658 private
```

按 alias 分页时用 --after 加上一页最后一个 pos。list 默认列出尚无意见的 pending 数据。用 SQL 查看分布可执行 `SELECT * FROM overview19 ORDER BY batch,alias,state`。

## 数据筛选方交接

每包只含一个来源、版本和分区。每行是 UTF-8 JSON 对象，必填非空字符串 prompt 和 answer，可带 group 及其他原始字段。工具轨迹可保存在额外字段中，原始文件请另行保留。没有合适的问答表示时，先保留原始格式，单独适配。来源使用标准仓库 ID，revision 使用固定上游提交或内部版本。每批使用唯一编号和唯一文件名，编号限 1 至 60 位英文字母、数字、下划线或短横线。单行上限 4,000,000 字节，解压后 JSONL 上限 512 MiB。未注明分区时自动隔离。请同时保存来源许可和筛选凭据。

```sh
python handoff19.py selected.jsonl private/R20_part01.zip R20_part01 org/dataset REVISION --split train
python registry19.py genesis19.sqlite import-batch private/R20_part01.zip next.sqlite
python registry19.py next.sqlite list --alias in-R20_part01
# 示例，按实际待审行号和真实审核意见替换参数
python registry19.py next.sqlite review in-R20_part01 0 reviewer01 revise '需核实答案依据' reviewed.sqlite
python registry19.py reviewed.sqlite verify
```

每次写入生成独立快照。按顺序从最新的成功版本继续，避免多人从同一旧版本写入后遗漏变更。失败时保留旧版。回滚时直接选择已核验的旧文件。同步备份原始 ZIP 和来源证明。旧 vault09 的 tick 仅适用于旧版候选库，本库请用 import-batch。

新包校验声明、行数、摘要和基本字段。重复批次、相同文件、同名不同内容及自带放行标记都会被拒绝。按规范化后的问题哈希与已登记地址和旧库比对。后到的测试或验证题会把同题 pending 地址改为 conflict。旧库保护范围和上游筛选范围不同，第 18 轮外部评测集只随包提供清单，后续数据仍需筛选方独立检查外部题库、上下文泄漏、语义近重复、许可和隐私。哈希冲突需复核，不能自动判定题意相同。仅从可信来源打开数据库和原文。此版本无自动联网同步或训练导出。

## 私有重建

把下列 11 个原包按原名放入 private 目录。Genesis-Data-11.zip、Genesis-Data-12.zip、Genesis-Raw-12.zip、Genesis-Raw-13.zip、Genesis-Review-13.zip、Genesis-Pilot-14.zip、Genesis-Audit-16.zip、Genesis-Queue-17.zip、Genesis-Review-18.zip、Genesis-Raw-18.zip、Genesis-Long-18.zip。第 15 轮的部分信号已随第 16 轮优先级表关联。重建仅针对原始发布版，后续审核和交接须单独备份。

```sh
python build19.py private rebuilt.sqlite
python registry19.py rebuilt.sqlite verify
```

用 registry19.json 对照初版汇总。重建时 SQLite 的物理布局可能不同，摘要用于验证同一份快照副本。
