# GPT-OSS-120B 开源复用调研（P0-03）

更新：2026-12-29 Asia/Shanghai  
证据标签：静态代码审计 / 厂商公开数据 / GitHub contents API / Hugging Face API。**没有**在本环境实际加载 120B。

钉死权重：`openai/gpt-oss-120b` @ `b5c939de8f754692c1647ca79fbf85e8c1e70f8a`（HF API 确认仍存在且为当前 sha）。

机器可读全文：`REUSE_SURVEY.json`（含 GitHub URL、commit SHA、许可证、文件路径、类/函数名、兼容性字段、可复用功能、需改处、移植方案、验证方法）。

## 结论摘要

| 用途 | 优先复用 | 状态 |
| --- | --- | --- |
| 推理服务 | vLLM + 官方 gpt-oss-120b recipe | 文件级存在，实机未跑 |
| 协议 | openai/harmony | 必需 |
| 权重/tokenizer | HF openai/gpt-oss-120b pinned | 已核 revision；LFS sha256 已登记 |
| 参考实现 | openai/gpt-oss torch/triton/responses_api | 参考，不默认生产 |
| SFT/LoRA | TRL + PEFT | 小模型验证过流程；120B 未验证 |
| 加速 SFT 备选 | Unsloth | 有 gpt-oss 相关代码命中，端到端未验证 |
| 配置化训练备选 | Axolotl / LLaMA-Factory | 文件/符号已登记；120B 兼容尚未验证 |
| RL | verl / OpenRLHF | 后置阶段；verl 有 GptOssToolParser |
| 公开评测补充 | lm-evaluation-harness | 不替代 Genesis 题集 |
| 多卡训练 | DeepSpeed | 全参阶段再考虑 |

## 逐项（文件/函数级）

详见 JSON。要点：

### openai/gpt-oss @ `277020131d524f06bed5f66b694a92ed7f6e5224`
- 许可 Apache-2.0
- `gpt_oss/torch/model.py`：`Transformer` / `TokenGenerator` / `RotaryEmbedding`
- `gpt_oss/triton/moe.py`：MoE
- `gpt_oss/responses_api/inference/vllm.py`：vLLM 后端
- `gpt_oss/evals/gpqa_eval.py`、`aime_eval.py`：官方评测入口
- README：**必须**使用 Harmony

### openai/harmony @ `abd677f7ac962629c808197caa1feb9e3e95d2b0`
- `python/openai_harmony/__init__.py`：`load_harmony_encoding`、`ReasoningEffort`、`StreamableParser`、`render_conversation_for_completion` 等
- `docs/format.md`、`tests/test_harmony.py`

### vLLM @ `32a5b8bc8b30fc18d3874560309a08ce29b8eaa0`
- `vllm/model_executor/models/gpt_oss.py`（引用 `transformers.GptOssConfig`）
- `vllm/reasoning/gptoss_reasoning_parser.py`
- `vllm/tool_parsers/gptoss_tool_parser.py`
- `vllm/parser/harmony.py`
- `recipes/models/openai/gpt-oss-120b.yaml`（正式）；`gpt-oss-20b.yaml` **仅工程冒烟**

### transformers @ `4c65d3e7283797846c02152f6fcec1d8bc86823c`
- `src/transformers/models/gpt_oss/modeling_gpt_oss.py`：`GptOssRMSNorm`、MoE 输出类型、`GenerationMixin`
- `configuration_gpt_oss.py`：`GptOssConfig`
- 由 `modular_gpt_oss.py` 生成，勿手改 generated 文件

### TRL / PEFT
- `trl/trainer/sft_trainer.py`：`SFTTrainer`（Stage1 已用）
- `trl/trainer/dpo_trainer.py`、`grpo_trainer.py`
- `peft`：`get_peft_model`、`tuners/lora`

### axolotl-ai-cloud/axolotl @ `96b794baccc552f3956a3a015692c20e5ac9f618`
- 许可 Apache-2.0
- `src/axolotl/train.py`：`train` / `setup_model_and_trainer`
- `src/axolotl/loaders/model.py`：`ModelLoader`
- `src/axolotl/loaders/adapter.py`：`load_lora` / `load_adapter`
- `src/axolotl/model_support/registry.py`：`register_model_support`（该 SHA **无** gpt-oss 专用 support 目录）
- `src/axolotl/integrations/kernels/README.md`：提及 `gpt_oss` / `GptOss` / `ExpertsInterface`
- GPT-OSS-120B / MXFP4 / Harmony：**尚未验证**端到端

### hiyouga/LLaMA-Factory（现名 LlamaFactory）@ `6f0ec85c4aca070985c00aaf9f4984f6d84bc759`
- 许可 Apache-2.0
- `src/llamafactory/train/tuner.py`：`run_exp` / `export_model`
- `src/llamafactory/train/sft/trainer.py`：`CustomSeq2SeqTrainer`
- `src/llamafactory/model/loader.py`：`load_model` / `load_tokenizer`
- `src/llamafactory/model/adapter.py`：`init_adapter` / `_setup_lora_tuning`
- 该 SHA code search **无** gpt-oss 命中；兼容性：**尚未验证**

### verl-project/verl @ `5b337616684d54adbecea4186599725c6c9ce13b`
- **注意**：任务入口原写 `volcengine/verl`，实际仓库为 `verl-project/verl`
- 许可 Apache-2.0
- `verl/trainer/main_ppo.py`：`run_ppo`
- `verl/trainer/sft_trainer.py`：`SFTTrainer`
- `verl/trainer/ppo/core_algos.py`：PPO/GRPO 核心
- `verl/experimental/agent_loop/tool_parser.py`：`GptOssToolParser`
- `tests/experimental/agent_loop/test_gpt_oss_tool_parser.py`：`test_gpt_oss_tool_parser`
- 工具解析有 gpt-oss 路径 ≠ 120B 训练已验证；MXFP4 / 完整 Harmony：**尚未验证**

### OpenRLHF/OpenRLHF @ `69686e5d108af8dfa7f8bcdbd9b5f741b1591a71`
- 许可 Apache-2.0
- `openrlhf/cli/train_sft.py` / `train_dpo.py` / `train_ppo_ray.py`
- `openrlhf/trainer/sft_trainer.py`：`SFTTrainer`
- `openrlhf/trainer/ppo_trainer.py`：`PPOTrainer` / `BasePPOTrainer`
- `openrlhf/models/actor.py`：`Actor`
- 该 SHA code search **无** gpt-oss 命中；与 verl **二选一**；兼容性：**尚未验证**

### 其他
- lm-eval / DeepSpeed：见 JSON。

## 明确不做

- 不把“仓库里有 gpt-oss 字样”写成“已兼容可训练”。
- 不用 20B 成绩冒充 120B。
- 不把评测题当训练数据。
