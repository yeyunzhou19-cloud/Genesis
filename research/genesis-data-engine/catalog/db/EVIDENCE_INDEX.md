# Genesis 审核证据与增量索引

这份私有快照关联第 19 轮登记库、审核库以及第 20、21 轮的质量证据。保留原库，使用独立 SQLite 文件和只读查询索引。不要把证据包当作候选批次再次入库。没有联网同步、训练导出或自动放行。避免在公共电脑上解压。

## 从哪里开始

先查看 priority.json。每一行的 pos 对应原库 in-G19-zh 的登记位置，raw_line 是上游行号，均从 0 起。group_id 相同的记录放在一起复核。优先级按组取最高级，保留每个独立信号。疑似地址可能是公共地点，同义或重复提示都需看原文，不能据此自动删除。正文仍在原始私有包。

|优先级|原因|组|行|
|---|---|---:|---:|
|1|疑似地址，复核隐私|4|8|
|2|同句实体标注有差异|20|40|
|3|含义或边界待查|4|8|
|4|高相似度提示|18|34|

合计 46 组、90 行。其中 9 行有派生练习，见 derived_probe。第四级只标记命中提示的题组，peer 用于另查最近邻，不能仅据相似分数把两个组直接合并。审核意见、权利和身份须另行留证。priority.json 只列队列，不写回旧库。

## 离线使用

在解压目录运行，使用 Python 3.12 和支持文件锁及硬链接的 Linux 本地磁盘。查询和测试只用标准库。

```sh
sha256sum -c SHA256SUMS
python -m unittest test_evidence_store
python verify_snapshot.py quality.sqlite cache
python evidence_store.py quality.sqlite group 38
python evidence_store.py quality.sqlite worklist
python lookup_index.py cache verify
```

verify_snapshot.py 可加 --registry 指向从 Genesis-Registry-R19.zip 解压的 genesis19.sqlite，逐条比较全部 1,561,049 个位置。查询指纹用 lookup_index.py cache find 后接 64 位十六进制规范化问题摘要。CLI 检查完整性后查询，批量访问请优先复用 Index 实例。索引不含答案、原文和授权信息。库中 zh.prompt_sha 使用 NFKC、大小写折叠和去非单词字符后的文本，raw_sha 保留原始字节摘要，避免两种哈希混用。

## 分组与隔离

quality.sqlite 存放 zh、nearest、probe、pair、overlaps、receipt 和只读视图。4,496 行归入 2,491 组。477 条派生练习仅作加载检查，按原题分组。PAWS-X 42,032 对单独存入隔离区，连通分组 10,116 个。其 37,464 个不同的规范化句子未命中本次登记问题或旧库候选和保护题的整题指纹。尚未覆盖包含统一任务前缀的原句、不同语言或语义改写。许可字段为 other。验证和测试分片只用于检查重叠，不入库。以上情况均不构成训练许可。

分组预检命令为 `python evidence_store.py quality.sqlite check-plan plan.csv`。输入 UTF-8 CSV，表头为 `dataset,pos,bucket`。dataset 取 zh、probe 或 pair，pos 分别指登记位置、原题登记位置、上游训练分片行号。bucket 取 A、B 或 C。重复地址、未知位置及同一已知组跨区会报错。仅检查提交的行，不做正式切分或审批。计划应一次包含所有相关行。跨数据集隐藏相似题、未登记原文或其他业务划分不在此检查范围。

## 增量与验证

```sh
python lookup_index.py cache add path/to/updated.sqlite
python lookup_index.py cache verify
```

从同一谱系的完整主库追加新分片。别名、正文摘要及地址数相同的来源假定不可变并跳过。原地改变问题提取方式、过滤规则、行号或规范化方式时，应在全新目录重建。缺失或改名的旧来源会被拒绝。所有新分片写成一个独立段，校验计数后原子替换目录清单。保持配套备份。写入期间已打开的查询可继续读取旧段。摘要校验用于发现文件意外损坏，不能替代可信分发。写入锁没有做多机并发验证。段数越多，单次查询要查阅的段越多。

使用原版四个私有包重建需 PyArrow 25.0.1。将 Genesis-Registry-R19.zip、Genesis-ReviewDB-R19.zip、Genesis-Quality-20.zip、Genesis-Evidence-21.zip 放在 private 目录，配合第 19 轮的索引执行 `python evidence_store.py rebuilt.sqlite build private cache`。全包摘要锁定。核对已交接的分组和相似度信号，不重新执行外部脚本、训练模型或计算嵌入。后续版本需另做对应交接。

## 容量测试边界

执行 `python bench_lookup.py`。以独立临时目录写入 10 段各 100 万个模拟指纹和行号，关闭重开并检查摘要、数据库完整性和行数，验证 1,000 个存在及 1,000 个不存在的指纹。耗时和文件大小见 index_report.json。命中时间在同一进程、完整校验后测得，受磁盘和缓存影响，不含首次载入或原文查询。本轮未做千万条真实文本、向量检索、长时并发或线上容量测试。模拟索引随测试结束删除。
