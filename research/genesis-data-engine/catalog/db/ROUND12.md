# 第十二轮私有候选快照

genesis12.sqlite 是完整候选库，含上版记录、隔离记录和受保护测试答案。不可公开或直接用于训练。恢复仅需解压此库，不要将第十一版重复合并。旧版原始文件和第十二轮待审原始分片分开保留。样本未完成人工审核和来源授权。没有与关机服务器合并。

复现时在 catalog/db 中用 batch08.py 对第十一版数据库及其 raw 目录再执行每来源上限 500 的增量导入，再执行 python skills12.py 新增后数据库 全新输出路径。使用 Python 3.12、PyArrow 25.0.1。intake12.json 记录第二次批处理，final12.json 为加上 120 条内部题的汇总。原有 4 条因跨批冲突转入隔离，新增 9 条隔离。sample08 联查 audit04 限 grade='C' 后有 303 条可复核。

工具题为同一模板下 24 组各 4 种决策，无真实外部操作。台账题为 24 条 98 行中文版本查找，不能代表超长上下文能力。按组拆分避免模板泄漏。运行 python -m unittest test_skills12 复核参考答案。

staged12.jsonl 的三份分片仅在原始资料区，尚未入库。stage12.py 使用 inventory11.json 和空目录重新抓取分片，使用前须逐项比较已登记的三条摘要。Aya 语言标记 zho 4909 条。Multilingual-Thinking 五种语言均非中文。UltraChat 只取 train_gen 第一分片。仅核对文件摘要与结构，不代表许可或内容审核通过。
