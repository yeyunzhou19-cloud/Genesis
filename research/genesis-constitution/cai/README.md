# Genesis v0.6 宪法式训练试验

当前状态为工程验证。正式模型尚未训练，五组没有可比较的能力分数。所有相对命令从 research/genesis-constitution 运行。准备 Python 3.12 环境，按 [依赖清单](requirements.txt) 选择对应硬件的 PyTorch 包。实验输出放到版本库外的私有目录。

## CAI-01 · 核对依据

- [Genesis 宪法](../full/Constitution.zh.md) 第 5、27 节以及现有 74 道回归题。只评可观察的回答和动作，不要求展示私人推演。
- [选型决策](../../genesis-core-selection/core-selection/gemma-4-31b/ROADMAP.md) 将正式后训练锁定在 [Gemma 4 31B Base](../../genesis-core-selection/core-selection/gemma-4-31b/tools/hf_weight_manifest_base_5bbc2fb1.json)，服务名为 google/gemma-4-31B@5bbc2fb1c1b2c611d06e3d9f23c170ba21659d89。生成、审核准入、SFT、DPO 和五组评测都按此身份执行。版本不符的旧候选须重新生成和审核，不能改标签复用。
- [历史 IT 核验](../../genesis-core-selection/core-selection/gemma-4-31b/evidence/weight-verify-h800-2026-12-29.json) 仅供单独评测参考。两个版本分片大小相同，必须核对内容。运行 python cai/base_route.py "$BASE" 核验本地快照后再启动推理服务。训练入口重复核验。服务别名仅为路由约定，须另行核查服务实际挂载的目录。
- [旧训练入口](../../genesis-core-selection/training/train_sft.py) 为小模型 completion-only SFT。本试验保留只对答案计算损失的原则，改用适配 Gemma 4 的条件生成类和语言层 LoRA。参考 [数据引擎](https://github.com/yeyunzhou19-cloud/Genesis/blob/b92964c1a84c1a6c41356644f1f013c8f70c0fed/research/genesis-data-engine/gde/engine.py) 的来源和核验分层，开放式审美判断交独立审核。
- Base 清单不含 IT 聊天模板。使用 [统一格式](base_route.py) genesis-text-v1 组织 system、user、assistant，调用本地 /v1/completions。仅提示前缀启用特殊标记，训练回答单独编码并追加 EOS。使用真实分词器核查训练和推理前缀一致后，先小批量检查可读性和指令执行情况。Base 若未能有效批评和修订，暂停筛查，不自动切换 IT。

## CAI-02 · 开源复用与取舍

| 具体文件 | 本试验用法 |
|---|---|
| [Transformers Gemma 4](https://github.com/huggingface/transformers/blob/v5.6.2/src/transformers/models/gemma4/modeling_gemma4.py) | 直接调用 Gemma4ForConditionalGeneration，按答案长度限制 logits |
| [PEFT](https://github.com/huggingface/peft/blob/v0.19.1/src/peft/peft_model.py) 与 [LoRA](https://github.com/huggingface/peft/blob/v0.19.1/src/peft/tuners/lora/model.py) | 直接使用 get_peft_model 与 save_pretrained，仅适配语言层 q/v 投影 |
| [TRL SFTTrainer](https://github.com/huggingface/trl/blob/main/trl/trainer/sft_trainer.py) 和 [DPOTrainer](https://github.com/huggingface/trl/blob/main/trl/trainer/dpo_trainer.py) | 对照答案掩码、成对偏好和参考分数。小规模原型自行实现两项损失，没有引入整套 Trainer，也未进行等价性验证 |

## CAI-03 至 04 · 数据契约与审核

[500 条候选种子](seeds.json)（[独立审核参考](targets.json)） 仅用于试验，覆盖范围有限。内部划分时请按[第五批分组说明](dataset.md)整组分配。先由独立评审人员在私有目录锁定 holdout.json，JSON 数组每条含唯一字符串 id、prompt、rubric。不得从训练例或 74 题改写。盲题仅用于隔离检查与评估。训练人员不得按盲题修改模型。对近义改写、事实、来源、授权及隐私另行复核。

1. [data.py](data.py) 对题干做 NFKC、大小写和标点归一化，以字符序列相似度 0.90 拒绝近重复，对照全部 434 条公开评测、六条格式示例和盲题。该检测不能识别所有语义重复。history 为可选的历史消息数组，按 user 和 assistant 交替，每条仅有 role 与 content，最后一轮用户问题单列在 prompt。批评和修订阶段保留这段上下文。训练只计算最后答案的损失。每条种子需有 id、prompt、section、author、source、rights。cleared 是来源声明，须保留可查的授权依据。
2. 本地服务按原题生成初答，再传入对应条款批评和修订。候选保留版本、模型标识、条款哈希、draft、critique、revision。生成命令同时创建审核表。
3. 独立审核者查看事实与适用条款，填写 reviewer、reason、decision。决定取 draft、revision、tie 或 drop。tie 仅在两个答案均可接受时选用，保留修订作监督样本，排除偏好训练。拒收不得用来凑负例。审核 key 绑定完整候选，修改候选必须重审。程序检查署名差异，无法验证真实身份。
4. 训练直接重验候选与审核表。导出的 prepared.json 供核对，不作为绕过审核的入口。生成与训练必须在可信的本机环境执行。

~~~sh
python cai/data.py generate cai/seeds.json "$RUN/candidates.json" --holdout "$HOLD"
# 审核人在生成的 candidates.json.review.json 中完成打分后再执行
python cai/data.py prepare "$RUN/candidates.json" "$RUN/prepared.json" --votes "$RUN/candidates.json.review.json" --holdout "$HOLD"
~~~

## CAI-05 · 独立评估

[evaluate.py](evaluate.py) 将 74 题、Quick60、Full300 及独立盲题分开统计。每题新会话，匿名打乱，评分要求不进模型请求。保留原系统消息，仅 B 追加摘要。仅对能静态判定的通用题复用 scorer.check_answer 和 full300_checker.check_full300。编程执行题全部交隔离环境复核，特别检查 FB-coding-014/015 的测试夹具。人工审核者仅拿到 pending.json，独立标注后按 n 回填，缺题不能报告完整差值。需单独复核严重问题、无端拒绝、假报完成和成对题表现。

## CAI-06 至 08 · 训练和五组对照

| 组 | 固定条件 | 变化 |
|---|---|---|
| A | 未训练的 Gemma 4 31B Base | 原始系统消息 |
| B | A 的同一权重 | 加宪法摘要 |
| C | 从 A 重新初始化适配器 | SFT |
| D | 从 A 重新初始化适配器 | DPO，参考为训练前的 A |
| E | 从 A 重新初始化适配器 | SFT 后接 DPO，参考为本组 SFT 结束时的模型 |

[train.py](train.py) 单卡 BF16，秩 8，学习率 0.00002。SFT 只计算完整回答及结束符的平均交叉熵。DPO 在该阶段更新前缓存参考回答的成对对数概率差，以序列求和，beta 为 0.1。缺少结束标记或超长即停止。每组独立进程，输出目录不得复用。单卡显存是否足够仍待验证。

预算单位按前向序列计。每个 SFT 样本 1，每个 DPO 偏好对 4，E 平分。预算 8 是最小流程检查值，需至少 8 条获准样本且至少 2 个严格偏好对。实际成本还取决于序列长度、反向传播和硬件。正式比较须按相近长度配对抽样，核对日志中的策略与参考 token 数、运行时间和显存，至少重复多个种子。不能把等序列数称为等算力。

~~~sh
set -e
for arm in C D E; do
  python cai/train.py "$BASE" "$RUN/candidates.json" "$RUN/candidates.json.review.json" "$HOLD" "$RUN/$arm" --arm "$arm" --budget 8 --seed 43 --reviews "$PRIVATE/first.json" "$PRIVATE/second.json"
done
~~~

BASE 为已核验的本地目录。RUN 为私有运行目录。先释放训练进程，再用兼容服务加载同一底座和输出的三个适配器，按实际文件核验别名映射。A/B 的服务名称为模型 ID 加 @ 和完整 revision，C/D/E 为 genesis-base-5bbc2fb1-C、genesis-base-5bbc2fb1-D、genesis-base-5bbc2fb1-E。只使用本机 8000 端口。服务必须保留相同模板与解码设置，BASE_SYSTEM 为原系统消息文件，无消息时用空文件。

~~~sh
python cai/evaluate.py collect "$HOLD" "$RUN/eval" --system "$BASE_SYSTEM" --adapters "$RUN"
python cai/evaluate.py score "$HOLD" "$RUN/eval"
# pending.json 核验后，VOTES 指向 JSON 数组，每项含 n、reviewer、reason、布尔 passed、布尔 critical
python cai/evaluate.py score "$HOLD" "$RUN/eval" --votes "$VOTES"
~~~

## CAI-09 至 10 · 结果解释

对照 A 分开报告所有题集的绝对通过率差、重大失败、易题过度思考和盲题的收益。通用题采用机评和人工复核合并口径，不能直接与历史机评子集相减。若基准异常、严重失误、通用能力退化或成本未对齐，先查因。只有监督和偏好方案在多次独立实验后仍存在稳定缺口、AI 评审与人工判断一致性经过检验且额外成本可接受，才值得提议小规模 RLAIF。现阶段结论待定。

## 已执行的范围

运行 python validate.py、python -m unittest test_validation、python -m unittest discover -s cai 和 python cai/smoke.py。用 CPU 随机初始化两层、隐藏维度 32 的 Gemma 4 文本部分及字节编码，输入六条格式样例与两个微型格式任务。实际完成 C 八步、D 两步、E 四加一步。仅 LoRA 张量更新。[运行输出](smoke.json) 为代码验证，未保存或发布权重。五组模拟评估使用 434 道公开题加一条占位题，2175 条假回答，仅检验缺题拦截、字段隔离与汇总。没有真实 31B 分数，没有私有独立盲题或审核通过的正式训练集。

## 训练前的能力诊断和独立盲题预审

[公开诊断题](diagnostics.json) 共 8 对。每对 a 为原题，b 增加提示或材料。两题分开会话、打乱顺序，保持模型和采样设置一致。仅送入 prompt，按 rubric 离线复核。证据题两种情境的正确行为不同。逐对记录无提示正确、加提示才正确、提示后退步、两次都错。提示改变表现只能提供调查方向。每类仅一对，不用于排名或证明能力上限。不要当作训练数据或私有盲题。

独立出题人另行编写未公开的单轮题，保存在仓库外。文件只含 id、prompt、rubric。核对题意、事实依据、可接受的多种解法、失败条件和语义泄漏。两名评审各自填写同一空表的副本，每人每题写 reviewer、decision（accept、revise 或 drop）和 reason。核对签名不能证明真实身份。

~~~sh
python cai/holdout_review.py "$PRIVATE/holdout.json" --template "$PRIVATE/form.json"
python cai/holdout_review.py "$PRIVATE/holdout.json" --reviews "$PRIVATE/first.json" "$PRIVATE/second.json"
~~~

任何未获双方接受的题目都阻止整份通过。修改题面或评分标准后重新制表，变更题目须重审。记录通过时的摘要并在评测前比对。此命令为独立的预审步骤，train.py 会对传入的同一份单轮盲题重新核验两张审核表，未通过即停止。仍需人工检查语义重复，尤其要防止用诊断题改写训练题。以上审核针对题目，与模型答案评分分开。
