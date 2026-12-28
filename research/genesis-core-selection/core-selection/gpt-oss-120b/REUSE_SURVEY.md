# GPT-OSS-120B 开源复用调研（P0-03）

更新：2026-12-29 Asia/Shanghai  
证据标签：静态代码审计 / 厂商公开数据 / GitHub API HEAD。**没有**在本环境实际加载 120B。

钉死权重：`openai/gpt-oss-120b` @ `b5c939de8f754692c1647ca79fbf85e8c1e70f8a`（HF API 确认仍存在且为当前 sha）。

机器可读全文：`REUSE_SURVEY.json`。

## 结论摘要

| 用途 | 优先复用 | 状态 |
| --- | --- | --- |
| 推理服务 | vLLM + 官方 gpt-oss-120b recipe | 文件级存在，实机未跑 |
| 协议 | openai/harmony | 必需 |
| 权重/tokenizer | HF openai/gpt-oss-120b pinned | 已核 revision |
| 参考实现 | openai/gpt-oss torch/triton/responses_api | 参考，不默认生产 |
| SFT/LoRA | TRL + PEFT | 小模型验证过流程；120B 未验证 |
| 加速 SFT 备选 | Unsloth | 有 gpt-oss 相关代码命中，端到端未验证 |
| 配置化训练备选 | Axolotl / LLaMA-Factory | 本轮 search 限流，标尚未验证 |
| RL | verl / OpenRLHF | 后置阶段 |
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

### 其他
- Axolotl / LlamaFactory / verl / OpenRLHF / lm-eval / DeepSpeed：SHA 与许可已登记；**GPT-OSS-120B 端到端兼容性本轮多为尚未验证**（部分因 GitHub search 403）。

## 明确不做

- 不把“仓库里有 gpt-oss 字样”写成“已兼容可训练”。
- 不用 20B 成绩冒充 120B。
- 不把评测题当训练数据。
