---
library_name: transformers
license: other
license_name: openmdw-1.1
license_link: https://openmdw.ai/license/1-1/
base_model: nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-Base-BF16
pipeline_tag: text-generation
tags:
  - nvidia
  - nemotron-labs-cascade-3
  - mixture-of-experts
  - reasoning
  - agentic-coding
  - tool-use
---

# Nemotron-Labs Cascade-3-30B-A3B

<p align="center">
  <a href="https://research.nvidia.com/labs/nemotron/nemotron-cascade-3/">Blog</a> ·
  <a href="#introduction">Introduction</a> ·
  <a href="#benchmark-results">Benchmark Results</a> ·
  <a href="#quick-start">Quick Start</a>
</p>

<img src="fig/nemotron-cascade-3-results.png" alt="Nemotron-Labs-Cascade-3-30B-A3B compared with Qwen3.6, Qwen3.8, Qwen4, Inkling2 Mini, and Muse Glimmer-30B on eight agentic coding benchmarks, including FrontierCode-AA 2.0, and GPQA-Diamond." width="1200" />

## Introduction

We introduce Nemotron-Labs Cascade-3, an open 30B Mixture-of-Experts (MoE) model with 3B activated parameters that delivers best-in-class agentic coding capabilities. To get there, we massively scaled environments and data for agentic coding, building nearly 1M environments and tasks across software engineering (SWE), terminal use, front-end coding, cybersecurity, and 3D creation. Cascade-3 builds on our earlier [Nemotron-Cascade](https://huggingface.co/collections/nvidia/nemotron-cascade) and [Cascade-2](https://huggingface.co/collections/nvidia/nemotron-cascade-2) work. It is trained with Cascade RL and multi-domain on-policy distillation (MOPD).

It is post-trained from [NVIDIA-Nemotron-3-Nano-30B-A3B-Base-BF16](https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-Base-BF16), the same base model as Nemotron-Cascade 2, and is released under the [OpenMDW License Agreement, version 1.1](https://openmdw.ai/license/1-1/).

## Benchmark Results

A dash indicates that a score is unavailable or omitted from their official report.

<!-- BEGIN REPORT RESULTS -->

<table style="width: 100%; border-collapse: collapse; font-family: sans-serif;">
  <thead>
    <tr style="color: #76B900; text-align: center;">
      <th style="padding: 8px; color: #76B900; text-align: left;">Benchmark</th>
      <th style="padding: 8px; color: #76B900; text-align: center">Qwen3.6 35B-A3B</th>
      <th style="padding: 8px; color: #76B900; text-align: center">Qwen3.8 27B</th>
      <th style="padding: 8px; color: #76B900; text-align: center">Muse Glimmer-30B</th>
      <th style="padding: 8px; color: #76B900; text-align: center">Inkling2 Mini 26B-A5B (loop)</th>
      <th style="padding: 8px; color: #76B900; text-align: center">Qwen4 35B-A3B</th>
      <th style="padding: 8px; color: #76B900; text-align: center">Nemotron-Labs-Cascade-3-30B-A3B</th>
    </tr>
  </thead>
  <tbody style="text-align: center;">
    <tr style="text-align: left; font-weight: bold;">
      <td colspan="7" style="padding: 8px; color: #76B900">Agentic Coding</td>
    </tr>
    <tr>
      <td style="text-align: left; padding: 4px 8px;">SWE Verified</td>
      <td>73.4</td><td>—</td><td>76.0</td><td>79.2</td><td>—</td><td>75.7</td>
    </tr>
    <tr>
      <td style="text-align: left; padding: 4px 8px;">SWE Multilingual</td>
      <td>67.2</td><td>—</td><td>66.9</td><td>73.7</td><td>—</td><td>73.1</td>
    </tr>
    <tr>
      <td style="text-align: left; padding: 4px 8px;">SWE Pro V1</td>
      <td>49.5</td><td>61.7</td><td>51.2</td><td>—</td><td>—</td><td>59.4</td>
    </tr>
    <tr>
      <td style="text-align: left; padding: 4px 8px;">SWE Pro V2</td>
      <td>—</td><td>—</td><td>—</td><td>—</td><td>—</td><td>95.3</td>
    </tr>
    <tr>
      <td style="text-align: left; padding: 4px 8px;">SWE Pro V2 (Hard)</td>
      <td>—</td><td>—</td><td>—</td><td>77.9</td><td>—</td><td>79.2</td>
    </tr>
    <tr>
      <td style="text-align: left; padding: 4px 8px;">DeepSWE v1.1</td>
      <td>—</td><td>42.2</td><td>—</td><td>48.2</td><td>61.8</td><td>55.4</td>
    </tr>
    <tr>
      <td style="text-align: left; padding: 4px 8px;">FrontierCode-AA 2.0</td>
      <td>—</td><td>14.9</td><td>—</td><td>15.1</td><td>16.1</td><td>15.7</td>
    </tr>
    <tr>
      <td style="text-align: left; padding: 4px 8px;">Terminal Bench 2.1</td>
      <td>44.9</td><td>73.0</td><td>51.7</td><td>71.6</td><td>85.7</td><td>85.3</td>
    </tr>
    <tr>
      <td style="text-align: left; padding: 4px 8px;">Terminal Bench 4.0</td>
      <td>0</td><td>3.3</td><td>—</td><td>5.6</td><td>19.9</td><td>19.1</td>
    </tr>
    <tr>
      <td style="text-align: left; padding: 4px 8px;">Terminal Bench 4.1</td>
      <td>0</td><td>—</td><td>—</td><td>—</td><td>21.2</td><td>18.5</td>
    </tr>
    <tr>
      <td style="text-align: left; padding: 4px 8px;">NL2Repo</td>
      <td>29.4</td><td>42.3</td><td>—</td><td>—</td><td>51.7</td><td>55.6</td>
    </tr>
    <tr>
      <td style="text-align: left; padding: 4px 8px;">CyberGym</td>
      <td>38.5</td><td>73.6</td><td>—</td><td>—</td><td>—</td><td>74.5</td>
    </tr>
    <tr style="text-align: left; font-weight: bold;">
      <td colspan="7" style="padding: 8px; color: #76B900">General Agent</td>
    </tr>
    <tr>
      <td style="text-align: left; padding: 4px 8px;">BrowseComp</td>
      <td>66.0</td><td>70.5</td><td>—</td><td>—</td><td>—</td><td>70.5</td>
    </tr>
    <tr>
      <td style="text-align: left; padding: 4px 8px;">Tau3</td>
      <td>67.2</td><td>75.5</td><td>—</td><td>—</td><td>—</td><td>72.9</td>
    </tr>
    <tr style="text-align: left; font-weight: bold;">
      <td colspan="7" style="padding: 8px; color: #76B900">STEM &amp; Reasoning</td>
    </tr>
    <tr>
      <td style="text-align: left; padding: 4px 8px;">AIME26</td>
      <td>92.7</td><td>—</td><td>94.7</td><td>—</td><td>—</td><td>93.8</td>
    </tr>
    <tr>
      <td style="text-align: left; padding: 4px 8px;">LiveCodeBench v6</td>
      <td>80.4</td><td>90.3</td><td>—</td><td>—</td><td>—</td><td>84.2</td>
    </tr>
    <tr>
      <td style="text-align: left; padding: 4px 8px;">GPQA-Diamond</td>
      <td>86.0</td><td>89.2</td><td>83.5</td><td>—</td><td>—</td><td>84.8</td>
    </tr>
    <tr>
      <td style="text-align: left; padding: 4px 8px;">HLE (no tool)</td>
      <td>21.4</td><td>30.0</td><td>22.0</td><td>—</td><td>—</td><td>15.4</td>
    </tr>
  </tbody>
</table>

<!-- END REPORT RESULTS -->

### Evaluation Setup

- For agentic coding, Cascade 3 supports mini-swe-agent, Claude Code, OpenCode, and OpenHands.
- For SWE evaluations, Cascade 3 uses mini-swe-agent 2.1.0 with `temperature = 1.0` and `top_p = 0.95`.
- For terminal evaluations, Cascade 3 uses mini-swe-agent 2.4.6 and Claude Code 2.1.332 with `temperature = 1.0` and `top_p = 0.95`.

## Model Architecture

| Property | Value |
| :--- | :--- |
| Architecture | `NemotronHForCausalLM` (`nemotron_h`) |
| Total parameters | 31,577,937,344 (approximately 30B; checkpoint index metadata) |
| Activated parameters | Approximately 3B (model designation) |
| Layers | 52: 23 Mamba, 23 MoE, 6 attention |
| Hidden size | 2,688 |
| Routed experts | 128; 6 selected per token |
| Shared experts | 1 |
| Attention heads / KV heads | 32 / 2 |
| Vocabulary size | 131,072 |
| Model configuration context limit | 1,048,576 tokens |

## Quick Start

Load [nvidia/Nemotron-Labs-Cascade-3-30B-A3B](https://huggingface.co/nvidia/Nemotron-Labs-Cascade-3-30B-A3B) directly from the Hugging Face Hub.

### Chat Template

```python
from transformers import AutoTokenizer

model_id = "nvidia/Nemotron-Labs-Cascade-3-30B-A3B"
tokenizer = AutoTokenizer.from_pretrained(model_id)
messages = [
    {"role": "system", "content": "You are a helpful assistant."},
    {"role": "user", "content": "Explain how to diagnose and fix a failing unit test."},
]

# Thinking mode (the template default).
prompt_thinking = tokenizer.apply_chat_template(
    messages, tokenize=False, add_generation_prompt=True, enable_thinking=True,
)

# Instruct mode: opens the assistant turn with an empty reasoning block.
prompt_instruct = tokenizer.apply_chat_template(
    messages, tokenize=False, add_generation_prompt=True, enable_thinking=False,
)
```

The template uses ChatML message boundaries (`<|im_start|>` and `<|im_end|>`). The generation prompt ends with `<think>` in thinking mode and `<think></think>` in instruct mode. Reasoning and the final answer are separated by `</think>`.

For multi-turn conversations, the template retains prior reasoning by default. Pass `truncate_history_thinking=True` to remove reasoning from assistant turns before the most recent user message while retaining their final responses. Assistant reasoning can be supplied inside the `content` field using `<think>...</think>` or in a separate `reasoning_content` field.

### vLLM Setup

Install `vllm>=0.25.1` and the Hugging Face CLI (`hf`). The command below downloads the model’s `nano_v3` reasoning parser and starts the server on one GPU.

```shell
MODEL_ID=nvidia/Nemotron-Labs-Cascade-3-30B-A3B
PARSER_PATH=$(hf download "$MODEL_ID" scripts/nano_v3_reasoning_parser.py)

export CUDA_VISIBLE_DEVICES=0
export VLLM_USE_DEEP_GEMM=0

vllm serve "$MODEL_ID" \
  --served-model-name nemotron-cascade-3 \
  --host 127.0.0.1 \
  --port 8000 \
  --tensor-parallel-size 1 \
  --dtype bfloat16 \
  --gpu-memory-utilization 0.85 \
  --max-model-len 1048576 \
  --attention-backend FLASH_ATTN \
  --compilation-config '{"cudagraph_capture_sizes":[1,2,4,8,16,32,64,128,256],"cudagraph_mode":"PIECEWISE","pass_config":{"fuse_allreduce_rms":false}}' \
  --enable-prefix-caching \
  --kv-cache-dtype auto \
  --logprobs-mode raw_logprobs \
  --mamba-cache-mode align \
  --reasoning-parser nano_v3 \
  --reasoning-parser-plugin "$PARSER_PATH" \
  --mamba-ssm-cache-dtype float32 \
  --max-logprobs 32 \
  --max-num-batched-tokens 32768 \
  --max-num-seqs 512 \
  --moe-backend flashinfer_cutlass \
  --default-chat-template-kwargs '{"enable_thinking":true,"truncate_history_thinking":false}' \
  --trust-remote-code \
  --enable-auto-tool-choice \
  --tool-call-parser qwen3_coder \
  --generation-config vllm \
  --override-generation-config '{"temperature":1.0,"top_p":0.95,"top_k":-1}'
```

The server exposes an OpenAI-compatible endpoint at `http://localhost:8000/v1`. Set the `model` field in API requests to `nemotron-cascade-3`. The server defaults to `temperature=1.0`, `top_p=0.95`, and `top_k=-1` (disabled).

## Testing Datasets:

**Data Collection Method by dataset** <br>
* Hybrid: Automated, Manually-Collected, Synthetic
**Labeling Method by dataset** <br>
* Hybrid: Automated, Manually-Labeled, Synthetic
**Properties:** This corpus comprises a mix of high-quality standard benchmarks and test suites for modern agentic AI. These benchmarks test model capabilities on tasks such as tool-calling and instruction following.

## Evaluation Datasets:

**Data Collection Method by dataset** <br>
* Hybrid: Automated, Manually-Collected, Synthetic
**Labeling Method by dataset** <br>
* Hybrid: Automated, Manually-Labeled, Synthetic
**Properties:** This corpus comprises a mix of high-quality standard benchmarks and test suites for modern agentic AI. These benchmarks test model capabilities on tasks such as tool-calling and instruction following.

## Inference

* **Acceleration Engine:** PyTorch
* **Test Hardware:**
    * NVIDIA Hopper
      - 1-8x H100
      - 1-8x H200
    * NVIDIA Blackwell
      - GB200

## Ethical Considerations

NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. Developers should work with their internal model team to ensure this model meets requirements for the relevant industry and use case and addresses unforeseen product misuse.

We advise against circumvention of any provided safety guardrails contained in the Model without a substantially similar guardrail appropriate for your use case. For more details: [Safety](./safety.md) and [Explainability](./explainability.md) Subcards.

For more detailed information on ethical considerations for this model, please see the Model Card++ [Bias](./bias.md), and [Privacy](./privacy.md) Subcards.

Please report model quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://www.nvidia.com/en-us/support/submit-security-vulnerability/).

## License

Use of this model is governed by the [OpenMDW License Agreement, version 1.1 (OpenMDW-1.1)](https://openmdw.ai/license/1-1/).
