# 开源实现复用审计

> 日期：2026-12-29（Asia/Shanghai）  
> 证据类型：**已实际执行**（`gh api` 读取 HEAD 与 contents）

## 结论

优先复用成熟公开接口，不自建完整推理引擎或评测平台。下列路径均在当日 default branch HEAD 上核实。

## 关键路径核实

| 项目 | HEAD SHA（短） | 路径 | 结果 |
| --- | --- | --- | --- |
| lm-evaluation-harness | 65a25f43 | lm_eval/evaluator.py | 存在；含 simple_evaluate / evaluate |
| vLLM | 32a5b8bc | vllm/benchmarks/serve.py | 存在 |
| vLLM | 32a5b8bc | benchmarks/serve.py | **不存在**（旧路径失效） |
| transformers | 4c65d3e7 | modeling_utils.py / generation/utils.py | 存在 |
| peft | ffbece50 | mapping_func.py / tuners/lora/ | 存在；含 get_peft_model |
| trl | 89afe583 | trl/trainer/sft_trainer.py | 存在；含 SFTTrainer |

完整 SHA 与用途见 `reuse-manifest.json`。

## 接入原则

1. 适配层只封装 Genesis 统一接口，内部调用上游稳定 API。
2. 钉死 SHA 记录在 manifest；升级需重新跑冒烟。
3. 保留各候选官方 tokenizer / chat template / 工具协议（含 Harmony）。
4. 不把上游许可证声明从衍生分发中删除。
