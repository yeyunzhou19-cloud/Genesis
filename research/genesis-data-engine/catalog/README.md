# Genesis 外部数据源清单 · 2026-12-30

[机器可读清单](sources.json) 记录 21 个 Hugging Face 仓库。规模来自所列切分、数据卡或预览，消息、题目、轨迹和 token 不能相加。许可栏仅记录发布页信息，不构成上游授权或商业可用结论。本批未下载全库、接受访问协议、执行第三方代码或启动训练。候选量不计入已有的 500 道宪法题。

## 首次抽样计划

优先各取 100 个不同对话树、数学原题、编程题作为人工审查单位。先核实上游与使用条件，固定完整仓库提交和文件摘要，再按语言、来源及难度分层，以固定种子 43 抽取。不要只看热门排序。OASST1 记录了 API 返回的版本，其他未固定版本的条目保持 null。版本号不表示已验证内容。

1. OASST1 按父节点恢复会话，同一树不跨集合。删除标识，核对祖先消息的审核状态、语言与回答质量。
2. NuminaMath-TIR 优先选择可用独立程序复算的题，拆分题面与答案，无法核实的证明题转人工。示例中二项式系数可独立算得 63/400，最小公倍数题为 28。预览截断，未把原回答判为通过。
3. OpenCodeInstruct 先核查来源和署名要求。数据卡提供测试字段，网页预览报扫描超限，尚未抽查实际代码。作者报告的通过率不能替代隔离环境独立测试。

任何外部样本进入训练前都须检查原始来源、个人信息、训练和评测重叠、按组去重及答案质量。先隔离公开题库，再对照 Genesis 的宪法题、Quick60、Full300 和独立盲题。通过人工审核后才可另行转换到 GDE 的训练记录格式。本目录不修改原有评分器，不向训练入口写入数据。

## 已执行的小样本检查

2026-12-30，按网页顺序检查预览字段，仅做问题定位，不估计全库比例。

- UltraFeedback 的 train_prefs 前 10 对可读取两端分数的记录，分别为 8.5/8.5、6.5/6.5、6/3、9/8、8/6、8.5/7.5、7/7、7.5/6、7.5/7、7.5/7.5。脚本标出 4 对同分，另外 6 对暂缓。同分不代表内容一样，需重审。
- COIG-CQIA 的 chinese_traditional 预览前 10 条，copyright 均未提供作者与版权信息。脚本隔离 10 条。此结论不外推至其他切分。
- Dolly 可见一条询问如何参与开源贡献的记录只确认可以参与，缺少行动步骤。OASST1 首条可见提问及回复能用父节点关联。GoEmotions 提供情绪标签，不能直接当作支持性对话范例。

## 分组与依据

| 用途 | 数据卡 | 领域 | 范围 | 发布页许可 |
|---|---|---|---|---|
| 优先抽样 | [OpenAssistant/oasst1](https://huggingface.co/datasets/OpenAssistant/oasst1) | 多轮对话 | train 约8.44万条消息 | Apache-2.0 |
| 优先抽样 | [AI-MO/NuminaMath-TIR](https://huggingface.co/datasets/AI-MO/NuminaMath-TIR) | 数学推理 | train 约7.24万行 | Apache-2.0 |
| 优先抽样 | [nvidia/OpenCodeInstruct](https://huggingface.co/datasets/nvidia/OpenCodeInstruct) | 代码 | train 500万行 | CC-BY-4.0 |
| 暂缓 | [databricks/databricks-dolly-15k](https://huggingface.co/datasets/databricks/databricks-dolly-15k) | 通用指令 | train 约1.5万行 | CC-BY-SA-3.0 |
| 暂缓 | [HuggingFaceTB/smol-smoltalk](https://huggingface.co/datasets/HuggingFaceTB/smol-smoltalk) | 通用指令 | train 约46万行 | Apache-2.0 |
| 暂缓 | [allenai/tulu-3-sft-mixture](https://huggingface.co/datasets/allenai/tulu-3-sft-mixture) | 通用指令 | train 约93.9万行 | ODC-BY |
| 暂缓 | [m-a-p/COIG-CQIA](https://huggingface.co/datasets/m-a-p/COIG-CQIA) | 中文 | chinese_traditional 约1110行 | 未确认 |
| 暂缓 | [BelleGroup/train_0.5M_CN](https://huggingface.co/datasets/BelleGroup/train_0.5M_CN) | 中文 | train 约51.9万行 | GPL-3.0 |
| 暂缓 | [BAAI/Infinity-Instruct](https://huggingface.co/datasets/BAAI/Infinity-Instruct) | 中文及综合 | 卡片推荐 Chat 约100万指令 | CC-BY-SA-4.0 |
| 暂缓 | [nvidia/Nemotron-Math-v2](https://huggingface.co/datasets/nvidia/Nemotron-Math-v2) | 数学推理 | 约34.7万题、700万轨迹 | CC-BY-4.0 + CC-BY-SA-4.0 |
| 暂缓 | [Salesforce/xlam-function-calling-60k](https://huggingface.co/datasets/Salesforce/xlam-function-calling-60k) | 工具调用 | 卡片6万条 | CC-BY-4.0 |
| 暂缓 | [google-research-datasets/go_emotions](https://huggingface.co/datasets/google-research-datasets/go_emotions) | 情绪理解 | simplified train 约4.34万行 | Apache-2.0 标签 |
| 暂缓 | [HuggingFaceH4/ultrafeedback_binarized](https://huggingface.co/datasets/HuggingFaceH4/ultrafeedback_binarized) | 偏好判断 | train_prefs 约6.11万对 | MIT |
| 暂缓 | [HuggingFaceH4/ultrachat_200k](https://huggingface.co/datasets/HuggingFaceH4/ultrachat_200k) | 多轮对话 | train_sft 约20.8万行 | MIT |
| 暂缓 | [HuggingFaceH4/Multilingual-Thinking](https://huggingface.co/datasets/HuggingFaceH4/Multilingual-Thinking) | 多语言 | train 约1000行 | Apache-2.0 |
| 暂缓 | [PleIAs/common_corpus](https://huggingface.co/datasets/PleIAs/common_corpus) | 科学与长文 | 全库约2.27万亿 token | 逐文档核查 |
| 排除 | [HuggingFaceH4/no_robots](https://huggingface.co/datasets/HuggingFaceH4/no_robots) | 创作与改写 | train 约9500行 | CC-BY-NC-4.0 |
| 排除 | [allenai/sciq](https://huggingface.co/datasets/allenai/sciq) | 科学问答 | train 约1.17万行 | CC-BY-NC-3.0 |
| 评测隔离 | [openai/gsm8k](https://huggingface.co/datasets/openai/gsm8k) | 数学 | main 约8790行 | MIT |
| 评测隔离 | [openai/openai_humaneval](https://huggingface.co/datasets/openai/openai_humaneval) | 代码 | test 164题 | MIT |
| 评测隔离 | [allenai/ai2_arc](https://huggingface.co/datasets/allenai/ai2_arc) | 科学 | ARC-Challenge 约2590行 | CC-BY-SA-4.0 |

## 维护

在此目录运行 python screen.py 和 python -m unittest -v。使用 python screen.py DATASET_ID local.jsonl 可统计本地逐行 JSON 的初筛状态。程序只输出计数，五个来源有专项字段规则，其余按来源状态处理。未实现通用授权判断、训练准入或自动刷新。更新时核查数据卡变化，补全版本、来源链与抽查记录。偏好数据同分、授权缺失或测试尚未通过均不得直接转入训练。创意写作、视觉审美与宪法专项仍缺合适的外部来源，优先另行原创。
