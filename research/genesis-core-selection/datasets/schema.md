# 数据字段

| 字段 | 含义 |
| --- | --- |
| sample_id | 唯一样本编号，含划分与任务名 |
| split | train / validation / test |
| task_category | 任务类别 |
| difficulty | easy / medium（按生成规则标注） |
| system | 系统提示 |
| input | 输入问题 |
| reference_answer | 程序算出的参考答案 |
| teacher_output | 教师的可见最终回答 |
| teacher_model | 教师模型名称 |
| teacher_revision | 教师模型 revision |
| verification_result | correct / wrong / no_answer_line |
| source | 数据来源 |
| license | 许可证 |
| quality_score | 核对正确为 1.0，否则 0.0 |
| dedup_key | 规范化输入的 SHA-256 前 16 位 |

## 冲突处理规则

多个教师给出不同答案时，按以下顺序决定：程序化验证器 > 可执行测试 > 参考资料 > 人工审核。多数投票不能作为唯一依据。
如果都无法判定，该样本标记为待审核，不进入训练。
