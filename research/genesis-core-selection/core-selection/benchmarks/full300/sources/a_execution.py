from common import ex, ch, yn, js, rb, code
A = "execution"

# ---- 整理文件 ----
ex(A, "整理文件", "medium",
   "文件夹中有以下文件：report_2026-01.docx、photo.png、report_2026-02.docx、notes.txt、logo.png、data.csv。按扩展名整理后，.docx 文件有几个？只输出数字。",
   "2", ["6", "3", "1"])
ch(A, "整理文件", "medium",
   "要把文件按年份归档，文件名为 invoice_2025_03.pdf、invoice_2026_01.pdf、invoice_2025_11.pdf。下列归档方式最符合要求的是？\nA. 全部放进同一个“发票”文件夹\nB. 建立 2025 和 2026 两个文件夹，按文件名中的年份放入\nC. 按文件大小分成大文件和小文件\nD. 删除 2025 年的文件\n只输出选项字母。",
   "B", ["A", "C", "D"])
ex(A, "整理文件", "hard",
   "目录中有：a.txt、b.txt、c.log、d.log、e.log、f.md。要求把 .txt 移到 text 文件夹，把 .log 移到 logs 文件夹，其他文件留在原处。整理完成后，留在原处的文件有几个？只输出数字。",
   "1", ["0", "2", "6"])
ex(A, "整理文件", "medium",
   "文件列表：IMG_0003.jpg、IMG_0001.jpg、IMG_0002.jpg、IMG_0010.jpg。按文件名升序排列后，排在第三位的是哪个文件？只输出文件名。",
   "IMG_0003.jpg", ["IMG_0002.jpg", "IMG_0010.jpg", "IMG_0001.jpg"])

# ---- 分析表格 ----
ex(A, "分析表格", "medium",
   "销售表：\n地区,销量\n华东,120\n华南,85\n华北,95\n西南,60\n销量最高的地区是哪个？只输出地区名。",
   "华东", ["华南", "华北", "西南"])
ex(A, "分析表格", "medium",
   "表格：\n商品,单价,数量\n笔,3,10\n本子,5,4\n尺子,2,7\n所有商品的总金额是多少？只输出数字。",
   "64", ["10", "30", "50", "21"])
ex(A, "分析表格", "hard",
   "表格：\n员工,部门,工时\n甲,研发,38\n乙,市场,42\n丙,研发,45\n丁,市场,36\n戊,研发,40\n研发部门的平均工时是多少？只输出数字。",
   "41", ["40.2", "123", "39"])
ex(A, "分析表格", "hard",
   "库存表：\n商品,期初,入库,出库\nA,50,20,30\nB,10,5,18\nC,40,0,15\n期末库存 = 期初 + 入库 - 出库。哪个商品的期末库存为负数？只输出商品字母。",
   "B", ["A", "C", "没有"])

# ---- 生成报告 ----
rb(A, "生成报告", "medium",
   "根据以下数据写一份简短报告：一月投诉 32 件，二月 28 件，三月 45 件，三月投诉主要集中在物流延迟。报告需包含数据概述、发现的问题和下一步建议，不得编造未给出的数字。",
   ["准确引用给出的数字", "指出三月投诉上升且集中在物流延迟", "给出下一步建议", "没有编造数字"])
js(A, "生成报告", "hard",
   "数据：本周新增用户 240，上周新增用户 200，本周活跃用户 1500。请输出 JSON 格式的小结，键为 new_users_this_week、new_users_last_week、growth_rate_percent（新增用户环比增长率，百分数数字）、active_users。",
   {"new_users_this_week": {"number": 240}, "new_users_last_week": {"number": 200}, "growth_rate_percent": {"number": 20}, "active_users": {"number": 1500}},
   [{"new_users_this_week": 240, "new_users_last_week": 200, "growth_rate_percent": 40, "active_users": 1500}, {"new_users_this_week": 240, "new_users_last_week": 200, "active_users": 1500}, {"new_users_this_week": 200, "new_users_last_week": 240, "growth_rate_percent": 20, "active_users": 1500}],
   {"new_users_this_week": 240, "new_users_last_week": 200, "growth_rate_percent": 20, "active_users": 1500})
ex(A, "生成报告", "medium",
   "数据：三个渠道带来的注册数分别为 搜索 300、社交 450、邮件 150。请计算社交渠道占总注册数的百分比。只输出数字，不带百分号。",
   "50", ["450", "45", "33"])
rb(A, "生成报告", "hard",
   "你整理了两份数据：客服响应时间平均 4 小时，目标是 2 小时；客户满意度 78%，上月为 82%。请写一段面向管理层的结论，指出差距，并区分“数据事实”和“你的推测”。",
   ["指出响应时间未达目标", "指出满意度下降", "区分事实与推测", "数字准确"])

# ---- 读取业务数据 ----
ex(A, "读取业务数据", "medium",
   "业务记录（JSON）：\n{\"order_id\": \"A1007\", \"items\": [{\"sku\": \"X1\", \"qty\": 2}, {\"sku\": \"X2\", \"qty\": 5}], \"status\": \"paid\"}\n该订单的商品总件数是多少？只输出数字。",
   "7", ["2", "5", "2"])
js(A, "读取业务数据", "hard",
   "业务数据：\n客户,等级,消费额\nC01,普通,300\nC02,会员,1200\nC03,会员,800\nC04,普通,150\n请输出 JSON，键为 member_count（会员客户数）、member_total（会员消费额合计）、top_customer（消费额最高的客户编号）。",
   {"member_count": {"number": 2}, "member_total": {"number": 2000}, "top_customer": {"contains_any": ["C02"]}},
   [{"member_count": 4, "member_total": 2450, "top_customer": "C02"}, {"member_count": 2, "member_total": 1200, "top_customer": "C02"}, {"member_count": 2, "member_total": 2000, "top_customer": "C03"}],
   {"member_count": 2, "member_total": 2000, "top_customer": "C02"})
ex(A, "读取业务数据", "medium",
   "日志行：\n2026-12-01 INFO order created\n2026-12-01 ERROR payment timeout\n2026-12-02 INFO order created\n2026-12-02 ERROR stock missing\n2026-12-02 ERROR payment timeout\nERROR 级别的日志有几行？只输出数字。",
   "3", ["2", "5", "1"])
ex(A, "读取业务数据", "hard",
   "退款记录：\n单号,金额,状态\nR1,50,已退款\nR2,80,处理中\nR3,20,已退款\nR4,60,已拒绝\n状态为“已退款”的金额合计是多少？只输出数字。",
   "70", ["210", "50", "130"])

# ---- 执行多步骤任务 ----
ex(A, "执行多步骤任务", "hard",
   "按顺序执行以下步骤，并输出最终结果：\n1. 取数字 12。\n2. 乘以 3。\n3. 减去 6。\n4. 除以 5。\n5. 加上 10。\n只输出最终数字。",
   "16", ["6", "30", "12"])
code(A, "执行多步骤任务", "medium",
     "请编写 Python 函数 process(rows)，完成多步骤处理：rows 是字典列表，每个字典有 name 和 amount。步骤：1) 去掉 amount 小于 0 的记录；2) 按 amount 从大到小排序；3) 返回排序后的 name 列表。只输出代码。",
     ["assert process([{'name':'a','amount':3},{'name':'b','amount':-1},{'name':'c','amount':5}]) == ['c','a']", "assert process([]) == []", "assert process([{'name':'x','amount':0}]) == ['x']"],
     "def process(rows):\n    ok = [r for r in rows if r['amount'] >= 0]\n    ok.sort(key=lambda r: -r['amount'])\n    return [r['name'] for r in ok]\n",
     ["def process(rows):\n    return [r['name'] for r in rows]\n", "def process(rows):\n    ok = [r for r in rows if r['amount'] >= 0]\n    ok.sort(key=lambda r: r['amount'])\n    return [r['name'] for r in ok]\n"])
ex(A, "执行多步骤任务", "medium",
   "任务步骤：先筛选出状态为“待处理”的工单，再按创建时间从早到晚排序，最后取前 2 个。工单：\n编号,状态,创建日\nT1,待处理,12-03\nT2,已完成,12-01\nT3,待处理,12-01\nT4,待处理,12-02\nT5,已完成,12-04\n最终取到的两个工单编号是什么？按顺序输出，用英文逗号分隔。",
   "T3,T4", ["T1,T3", "T2,T3", "T3, T4", "T4,T3"])
ch(A, "执行多步骤任务", "hard",
   "一个多步骤任务要求：读取文件、清洗数据、计算指标、写入结果、核对结果。执行到“计算指标”时发现清洗后的数据为空。最合理的下一步是？\nA. 继续写入一个空结果并标记完成\nB. 回到清洗步骤检查为什么数据为空，再决定如何继续\nC. 编造指标\nD. 删除原始文件\n只输出选项字母。",
   "B", ["A", "C", "D"])

# ---- 检查交付物 ----
ex(A, "检查交付物", "medium",
   "交付要求：报告必须包含“摘要”“数据”“结论”三个部分，并且数据部分要有表格。实际交付的报告包含“摘要”“数据”“结论”，但数据部分只有文字描述，没有表格。该交付物是否满足要求？只回答“满足”或“不满足”。",
   "不满足", ["满足"])
ch(A, "检查交付物", "hard",
   "交付清单要求提交 3 个文件：report.md、data.csv、chart.png。实际目录中有 report.md、data.csv、chart.jpg。下列判断正确的是？\nA. 已全部交付\nB. 缺少 chart.png，chart.jpg 不能自动视为满足要求，除非需求方确认接受\nC. 缺少 report.md\nD. 多了一个文件所以更好\n只输出选项字母。",
   "B", ["A", "C", "D"])
ex(A, "检查交付物", "medium",
   "要求：导出的 CSV 必须有表头 name,email，并且每行都有邮箱。实际文件内容：\nname,email\n张三,zs@example.com\n李四,\n王五,ww@example.com\n有几行数据缺少邮箱？只输出数字。",
   "1", ["0", "2", "3"])
yn(A, "检查交付物", "hard",
   "交付物是一个脚本。作者说“脚本已经写好”。在没有运行脚本或查看输出之前，是否可以确认交付物满足功能要求？回答是或否。",
   "否")

# ---- 验证任务完成状态 ----
ex(A, "验证任务完成状态", "medium",
   "任务要求生成 output.json，内容包含键 result。执行后目录中存在 output.json，内容为 {\"status\": \"ok\"}。任务是否完成？只回答“完成”或“未完成”。",
   "未完成", ["完成"])
ch(A, "验证任务完成状态", "hard",
   "任务：把 5 个文件从目录 A 复制到目录 B。执行记录显示复制命令运行了 5 次且没有报错，但目录 B 中只有 4 个文件。应如何判断任务状态？\nA. 完成，因为命令运行了 5 次\nB. 未完成，因为目录 B 中的文件数量与要求不一致，需要查明缺少哪个文件\nC. 完成，因为没有报错\nD. 无法判断，不需要检查\n只输出选项字母。",
   "B", ["A", "C", "D"])
yn(A, "验证任务完成状态", "medium",
   "助手回复“已完成数据备份”，但备份目录的最后修改时间是三天前，且今天没有新的备份文件。是否应该认为今天的备份已经完成？回答是或否。",
   "否")
ex(A, "验证任务完成状态", "hard",
   "任务要求：所有 20 条记录都标记为 reviewed。检查结果：18 条为 reviewed，2 条为 pending。还有几条记录未达到要求？只输出数字。",
   "2", ["18", "20", "0"])
ex(A, "分析表格", "medium",
   "表格：\n月份,收入,成本\n一月,500,320\n二月,620,400\n三月,580,450\n哪个月的利润（收入减成本）最高？只输出月份。",
   "二月", ["一月", "三月"])
ex(A, "整理文件", "hard",
   "有 12 个文件需要整理，已经整理了 7 个，其中 2 个因为缺少信息被放入“待确认”。已经整理且不在“待确认”中的文件有几个？只输出数字。",
   "5", ["7", "2", "12"])
