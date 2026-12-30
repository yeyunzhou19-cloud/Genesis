# 第十三轮独立预筛索引

本轮只建立行号索引，不改动第十二轮 SQLite 候选库。所有来源仍在 hold。BELLE 和 COIG 的原始文件位于 Genesis-Raw-13.zip，其余三个文件沿用 Genesis-Raw-12.zip。仅限私有审阅，原文未脱敏，未经授权核查不得用于训练或公开。manifest13.json 记录五份文件的来源、版本和本次实测摘要。

在 catalog/db 用 Python 3.12 和 PyArrow 25.0.1 执行。先将五个文件放进同一私有目录，使用第十二轮原始数据库和全新输出目录。失败时弃用不完整目录。命令如下。

```sh
python -m unittest test_screen13
python screen13.py "$PRIVATE/genesis12.sqlite" "$PRIVATE/raw" "$PRIVATE/review13" && python sample13.py "$PRIVATE/review13"
```

queue.tsv 按 manifest 顺序优先保留首条输入，行号从零开始。读取 JSONL 用物理行，Parquet 用全文件行号。只做基础格式、长度、部分联系方式与控制字符、回声回答、保护题及首问归一化查重。任一用户轮命中保护题则剔除。标点或大小写不同可能被合并，语义近似、隐私和答案泄漏仍需复核。各行只计首个拦截原因。

chat 的 open_multi 表示末轮是用户请求。保留供审查历史轮次或后续补答，不能把用户请求当答案。thinking 只检查 user 与 final，未使用分析字段，未验证答案真伪。aya 的 zho 是上游语言标记。belle、coig 未逐条确认中文比例。尚未核查行级版权、上游生成条款与评测污染。

review13.csv 使用固定随机种子按来源及类型各抽最多 50 行，仅提供定位信息。分层抽样不能直接估算全库准确率。复核时记录许可依据、隐私、语言、答案正确性、结论和理由。任何审核都不会自动开放训练。
