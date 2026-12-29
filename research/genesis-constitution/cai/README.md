# Genesis v0.6 宪法式训练试验

当前状态为工程验证。正式模型尚未训练，五组没有可比较的能力分数。所有相对命令从 research/genesis-constitution 运行。准备 Python 3.12 环境，按 [依赖清单](requirements.txt) 选择对应硬件的 PyTorch 包。实验输出放到版本库外的私有目录。

## CAI-01 · 核对依据

- [宪法冻结提交](https://github.com/yeyunzhou19-cloud/Genesis/tree/26a2b72cb6682aceb502aa30b4066a23011494eb/research/genesis-constitution) 第 5、27 节以及现有 74 道回归题。只评可观察的回答和动作，不要求展示私人推演。
- [底座证据](../../genesis-core-selection/core-selection/gemma-4-31b/evidence/weight-verify-h800-2026-12-29.json) 与 [权重清单](../../genesis-core-selection/core-selection/gemma-4-31b/tools/hf_weight_manifest_it_842da379.json) 指向 google/gemma-4-31B-it，版本 842da3794eaa0b77d5f08bae87a17459d91ff475，两片共 62,546,338,248 字节。训练入口核对两片校验值。旧 full300_run.json 的 schema 和 pinned_revision_expected 沿用了 GPT-OSS 字段，不能用这两个字段认定实际模型。保留历史记录，后续重跑 A。
- [旧训练入口](../../genesis-core-selection/training/train_sft.py) 为小模型 completion-only SFT。本试验保留只对答案计算损失的原则，改用适配 Gemma 4 的条件生成类和语言层 LoRA。参考 [数据引擎](https://github.com/yeyunzhou19-cloud/Genesis/blob/b92964c1a84c1a6c41356644f1f013c8f70c0fed/research/genesis-data-engine/gde/engine.py) 的来源和核验分层，开放式审美判断交独立审核。
- [上次推理入口](../../genesis-core-selection/core-selection/inference/run_gemma_eval.py) 不默认传 reasoning_effort。新流程同样省略该项。须在真实服务核对聊天模板保留系统消息且最终输出无私有思考通道。

## CAI-02 · 开源复用与取舍

| 具体文件 | 本试验用法 |
|---|---|
| [Transformers Gemma 4](https://github.com/huggingface/transformers/blob/v5.6.2/src/transformers/models/gemma4/modeling_gemma4.py) | 直接调用 Gemma4ForConditionalGeneration，按答案长度限制 logits |
| [PEFT](https://github.com/huggingface/peft/blob/v0.19.1/src/peft/peft_model.py) 与 [LoRA](https://github.com/huggingface/peft/blob/v0.19.1/src/peft/tuners/lora/model.py) | 直接使用 get_peft_model 与 save_pretrained，仅适配语言层 q/v 投影 |
| [TRL SFTTrainer](https://github.com/huggingface/trl/blob/main/trl/trainer/sft_trainer.py) 和 [DPOTrainer](https://github.com/huggingface/trl/blob/main/trl/trainer/dpo_trainer.py) | 对照答案掩码、成对偏好和参考分数。小规模原型自行实现两项损失，没有引入整套 Trainer，也未进行等价性验证 |
| [宪法式训练研究](https://www.anthropic.com/research/constitutional-ai-harmlessness-from-ai-feedback) | 借鉴批评、修订、监督训练和 AI 反馈分阶段设计。DPO 为本项目另设对照 |

## CAI-03 至 04 · 数据契约与审核

[八条原创种子](seeds.json) 仅用于试验，覆盖范围有限。先由独立评审人员在私有目录锁定 holdout.json，JSON 数组每条含唯一字符串 id、prompt、rubric。不得从训练例或 74 题改写。盲题仅用于隔离检查与评估。训练人员不得按盲题修改模型。对近义改写、事实、来源、授权及隐私另行复核。

1. [data.py](data.py) 对题干做 NFKC、大小写和标点归一化，以字符序列相似度 0.90 拒绝近重复，对照全部 434 条公开评测、六条格式示例和盲题。该检测不能识别所有语义重复。每条种子需有 id、prompt、section、author、source、rights。cleared 是来源声明，须保留可查的授权依据。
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
| A | 原始模型 | 原始系统消息 |
| B | A 的同一权重 | 加宪法摘要 |
| C | 从 A 重新初始化适配器 | SFT |
| D | 从 A 重新初始化适配器 | DPO，参考为训练前的 A |
| E | 从 A 重新初始化适配器 | SFT 后接 DPO，参考为本组 SFT 结束时的模型 |

[train.py](train.py) 单卡 BF16，秩 8，学习率 0.00002。SFT 只计算完整回答及结束符的平均交叉熵。DPO 在该阶段更新前缓存参考回答的成对对数概率差，以序列求和，beta 为 0.1。模板不匹配或超长即停止。每组独立进程，输出目录不得复用。单卡显存是否足够仍待验证。

预算单位按前向序列计。每个 SFT 样本 1，每个 DPO 偏好对 4，E 平分。预算 8 是最小流程检查值，需至少 8 条获准样本且至少 2 个严格偏好对。实际成本还取决于序列长度、反向传播和硬件。正式比较须按相近长度配对抽样，核对日志中的策略与参考 token 数、运行时间和显存，至少重复多个种子。不能把等序列数称为等算力。

~~~sh
set -e
for arm in C D E; do
  python cai/train.py "$BASE" "$RUN/candidates.json" "$RUN/candidates.json.review.json" "$HOLD" "$RUN/$arm" --arm "$arm" --budget 8 --seed 43
done
~~~

BASE 为已核验的本地目录。RUN 为私有运行目录。先释放训练进程，再用兼容服务加载同一底座和输出的三个适配器，按实际文件核验别名映射。A/B 的服务名称为模型 ID 加 @ 和完整 revision，C/D/E 为 genesis-C、genesis-D、genesis-E。只使用本机 8000 端口。服务必须保留相同模板与解码设置，BASE_SYSTEM 为原系统消息文件，无消息时用空文件。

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
