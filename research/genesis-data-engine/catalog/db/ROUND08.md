# 第八轮公开数据分批导入

需要 Python 3.11+ 和 PyArrow（测试使用 25.0.1）。在 catalog/db 下运行。仅接收 external.json 已锁定的三个训练分片。单独准备私有目录，使用 dialog.parquet、math.parquet、code.parquet，勿上传。须先核实数据使用权限。

```sh
python -m unittest discover
python batch08.py "$PRIVATE/genesis07.sqlite" "$PRIVATE/genesis08.sqlite" "$RAW" 500
```

最后参数是每来源本批新增上限 1–2000，按文件顺序读取，非全库随机样本。续批使用上次输出为输入和全新输出路径。耗尽时拒绝产生空批次。保留旧库，重算审核级别。异常回滚。训练视图保持关闭。仅保留已审核对话树的首轮首选回答，代码依赖上游测试分，未执行外部代码。联系方式规则有误报和漏报。来源初筛之前跳过的无效行不计入汇总。

sample08 仅存私有复核索引。每批仅抽新增 C 级，按来源及末轮问题长度（≤120、121–400、>400 字符）分层，各取向上取整的 10%。查看时连接当前审核表，过滤后来被隔离的条目。

```sql
SELECT s.batch,s.stratum,s.id,a.question,a.answer
FROM sample08 s JOIN audit04 a ON a.id=s.id
WHERE a.grade='C' ORDER BY s.batch,s.stratum,s.id;
```

人工核对隐私、授权、事实、题意和答案。出现严重问题时暂停对应来源并扩大复核。抽样不赋予训练许可。

synthetic08.json 仅是 python test_batch08.py "$PRIVATE/genesis07.sqlite" 的临时模拟结果，文件哈希由测试专用清单注入，不是实际公开数据。另有单元测试检查正式清单拒绝模拟文件、保护题拦截及重复导入。本地没有真实分片，未验证其全量内存和运行时间。对话根节点与全库相似度索引仍占内存，先小批试跑。
