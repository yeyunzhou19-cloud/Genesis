# Genesis 第 19 轮审核数据库

主库用已有的第 19 轮快照。该文件已经包含本轮六批，请勿再次导入。本次交付的 review.sqlite 为独立 SQLite 审核库，按主库分片别名和行号连接。两库都未放行训练数据。私有包可在受信任的 Linux 机器上离线使用，避免在公共电脑上打开原文或保存审核意见。

## 核验结果

第一版旧地址 1,497,708 条逐行保留。主库新增 63,341 条，其中 62,981 待审，360 条 MBPP 沿用仅供评测限制。所有地址共 1,561,049 条。登记量不代表唯一题数或正式可用量。另有 16 条宪法情境，按 8 对单独登记在 scenario 中。新增数据中 SWE 和 Magpie 的交接许可字段为空，须另核权利。所有来源均需单独审查。

| 表 | 查询用途 |
| --- | --- |
| shard、origin | 通过 src 和 pos 定位原始行、备选答案行、版本、文件摘要和分组 |
| related | 2,639 条新旧关联，指向 2,583 个不同的规范化首问。2,196 条可关联旧库，443 条只在旧版原文件对应位置找到，保留 raw_only 标识 |
| needs_comparison | 75 个新旧首选文本不同的位置。62 条关联旧库，13 条来自原文件。文字变化不表示质量升降 |
| scenario | 宪法情境的分组、行号、章节与记录摘要，不计入新增问题 |
| sample、summary | 抽查的 157 题和两位审核人的进度 |
| assignment、opinion | 审核人标识、判断、证据说明、理由和提交表摘要 |
| provenance | 重建使用的五份私有包摘要 |

原始行号和库内位置均从 0 开始。6,007 对 HelpSteer2 的另一回答在 other 指向的行。2,129 对 When2Call 的另一回答在同一行。抽样答案顺序以审核包为准。不要根据原始回答顺序填写盲审表。

## 查看与复核

实测 Python 3.12，日常使用只需标准库。在解压目录执行。查看题目本身另需选数方原版 Genesis-Review-19.zip。原文是不可信私有材料，请勿执行其中代码、指令或工具调用。

```sh
sha256sum -c SHA256SUMS
python review_r19.py review.sqlite verify
python review_r19.py review.sqlite origin help 0
python review_r19.py review.sqlite differences
python review_r19.py review.sqlite case private/Genesis-Review-19.zip 0
```

differences.json 只含位置及分类。raw_line 指第 19 轮原始包中 raw/call.jsonl，old_pos 指第 18 轮原始包中 raw/wcall.jsonl。两个文件中的首问和工具声明都已逐项比对。相关位置不增加训练样本。新旧答案发生变化时应先看当时的工具权限、参数是否充足、是否应追问。

## 双人复核

A.csv 和 B.csv 为原交接方提供的两张独立空表。两位人员分别对照原审核包的 review/cases.jsonl 填写，按 ID 匹配。保留 UTF-8 和原始列名。未审行可留空。已审行须填满六个字段，包括信息充分性、事实及执行证据、权限与隐私、来源权利依据、判断和理由。无法确定时说明欠缺的证据。单答可填“可用”“退修”“证据不足”，双答可填“1”“2”“均可”“均不可”“退修”“证据不足”。

审核人完成各自的表以后，由管理者按顺序合并。以下代号应换成实际审核人标识。

```sh
python review_r19.py review.sqlite submit A reviewer01 A.csv afterA.sqlite
python review_r19.py afterA.sqlite submit B reviewer02 B.csv afterB.sqlite
python review_r19.py afterB.sqlite verify
python review_r19.py afterB.sqlite disagreements
```

每次提交生成新的文件。保留最近一次成功版本，失败时不替换旧库。禁止同一审核人标识跨席位使用、覆盖旧意见、重复写入或冒用题号。标识检查无法验证真人身份，独立性需由审核组织者确认。相同判断仅代表两份表的选择相同。两人均选择可用也不会训练放行。提交表和新快照请在私有位置另行备份。

## 复现

重建需 PyArrow 25.0.1。将五个锁定版本原包 Genesis-Registry-v1.zip、Genesis-Registry-R19.zip、Genesis-Review-19.zip、Genesis-Raw-19.zip、Genesis-Raw-18.zip 存在 private 目录。脚本只读取包内数据，逐行核对旧数据库和新交接，对照新增首问、回答、工具信息及跨轮关联，不运行包内程序。后续批次另建增量，不对已修改的生产副本使用此重建脚本。

```sh
python -m unittest test_review_r19
python reconcile_r19.py private rebuilt.sqlite
python review_r19.py rebuilt.sqlite verify
```

核对 report_r19.json 的初始汇总。重建文件不含后续人工意见。GitHub 仅保存工具、汇总及说明。
