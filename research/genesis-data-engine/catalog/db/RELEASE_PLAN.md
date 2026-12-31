# Genesis 第 22 轮库存分级与配比试算

适用于第 19 轮主库和审核快照、第 21 轮证据库、第 22 轮审核协调人交接包。本版本只生成审核顺序和配比方案。不要把协调人材料或标注建议交给尚未独立作答的盲审员。公开仓库只放工具、说明和汇总。私有包应在可信电脑上保存。

## 先看哪些文件

- mix.csv 提供面向选数方的六类库存和数量缺口。只含统计数字。
- plan.sqlite 存放全部 1,561,049 个地址的证据等级、原因和粗分类。正文、模型权重和旧库不随包重复分发。
- queue.json 按来源及行号列出 778 条优先项。并非全部已确认错误。
- coordinator.json 是其中 109 条中文优先项的分组索引，仅供协调人。原题可用 in-G19-zh 和 pos 在登记库定位。第 22 轮 67 行中 48 条命中上轮清单，净增 19 行。累计 65 组，其中 10 行存在派生练习。标记 continuous 的连续 14 条优先独立复标，不得覆盖原标注。审核样本编号保留。
- release_receipt.json 锁定本份数据库摘要、代码和四份输入的版本绑定、汇总结果。versions 目录包含按版本编号保存的试算方案。摘要用于发现变化，没有提供数字签名或真人身份验证。

## 如何理解自动分级

| 等级 | 含义 | 条数 |
|---|---|---:|
| 0 | 保留原库隔离、未完结、冲突状态 | 855,331 |
| 1 | 优先复核。代码 608、工具回答变化 61、中文题 109 | 778 |
| 2 | 缺少独立正确性证据，含仅静态检查或来源自报 | 564,448 |
| 3 | 有局部证据，如原文匹配、实体区间或数字一致 | 139,380 |
| 4 | 旧记录有十项程序测试正常返回，且未命中更优先的风险规则 | 1,112 |

这些等级衡量检查证据。不能据此判断知识水平、许可是否成立或答案在所有输入上是否正确。第 4 级未重新执行外部代码。第 1 级不额外计入常规候选。升级或降级仅在本次分析副本中发生。

## 配比假设

百万条是建设目标。本次按样本数试算，六类整数百分比由 sample_weights.json 指定，尚未定为正式配比。按最大余数法分配目标，尾数相同时按类别键排序。每个地址只归入一个方向，按来源保守映射，并参考中文合成数据中的编程、数学和推理标签。长文按来源归类，尚未实测底座分词长度。通用英文阅读、通用约束、编辑等暂不硬分。未对各条人文知识、难度、工具可执行性和长程依赖做语义认证。

常规监督微调待审 696,804 条，其中 234,836 条未分配方向。另有偏好样本 8,136 条，单独列出。各方向最多计入其目标值，在现有映射及权重下覆盖上限为 424,004 条，候选缺口为 575,996 条。普通候选仍可能因授权、重复、隐私、审核失败和评测污染而减少。调整权重或重分类会改变试算结果。16 条独立宪法情境、3,840 条旧候选和外部隔离句对未加入分母。宪法方向常规候选为零不代表没有编写情境。

## 使用

在解压目录用 Python 3.12 标准库运行，使用支持硬链接的私有本地目录。位置从 0 开始。

```sh
sha256sum -c SHA256SUMS
python -m unittest test_release_plan
python release_plan.py plan.sqlite summary
python release_plan.py plan.sqlite locate in-G19-zh 3916
python release_plan.py plan.sqlite plan --target 1000000 --weights sample_weights.json
python release_plan.py plan.sqlite preflight release_receipt.json
```

当前 preflight 会核对文件摘要、规则、数据库完整性和计数，然后以退出码 2 阻止训练。当前快照没有批准记录，未获取独立审核意见，授权、隐私和评测隔离未完成签核，也没有正式指定分词模板及令牌预算。此工具是只读阻断检查，不提供通过或导出路径。后续正式放行须另接可信审批来源、验证逐条准入和实际分词结果。切勿通过修改标记绕过检查。

## 新方案和版本比较

复制 sample_weights.json 为 weights.json，修改六个整数使总和为 100。为新方案指定父版本。命令中的 OLD 和 NEW 使用实际文件名代替。

```sh
python plan_versions.py freeze plan.sqlite release_receipt.json versions --parent versions/OLD.json --weights weights.json
python plan_versions.py diff versions/OLD.json versions/NEW.json
```

相同输入、参数和父版本复用同一方案。不同库存禁止直接做配比差额比较。该机制冻结的是配比提案，不包含训练样本或权重。没有永久服务在后台更新。

## 从原始快照重建

在独立的 inputs 目录下准备 Genesis-Registry-R19.zip 内的 genesis19.sqlite、Genesis-ReviewDB-R19.zip 内的 review.sqlite、Genesis-EvidenceDB-R21.zip 内的 quality.sqlite 及原版 Genesis-Evidence-22.zip。不要用已有新审核意见的文件覆盖这些输入。

```sh
python release_plan.py rebuilt.sqlite build inputs > rebuilt_receipt.json
```

构建按摘要锁定四个输入，校验 3,996 对上游位置和 67 条复核提示。重建请比较版本编号及汇总，SQLite 物理布局可能随环境变化。没有新增训练题目，没有改动原始数据。
