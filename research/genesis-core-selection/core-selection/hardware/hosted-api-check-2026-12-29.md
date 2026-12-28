# 在线调用已部署模型的核对（2026-12-29）

负责人提出：现在只是测试，还没有开始训练，可以改用别人已经部署好的在线模型，不必自己下载权重。

本记录只核对公开目录，没有注册、没有开通付费接口、没有发出模型请求，也没有产生费用。

## 结论

在线调用可以用于先测答题能力，省掉约 276GB 权重下载和为装模型租卡。它不能代替自托管的速度、显存、并发和后训练测量。各托管方的精度和上下文上限不同，分数只代表该接口上的表现。

| 候选 | 核对结果 | 证据 |
| --- | --- | --- |
| A google/gemma-4-12B-it | NanoGPT 目录有 `gemma-4-12b-it`，`owned_by` 为 google。页面标价每百万输入 0.05 美元、输出 0.25 美元，上下文 32.8K，并写明 2027-01-04 下线。OpenRouter 公开模型列表没有它。Featherless 精确查询 `google/gemma-4-12B-it` 返回 404。DeepInfra 模型列表没有它。 | 厂商或平台公开目录，尚未实际调用 |
| B nvidia/Nemotron-Labs-Cascade-3-30B-A3B | Featherless 有页面，标 FP8、上下文 32K、Cold。接口状态字段为 `not_deployed`，`is_loadable_by_user` 为 true。未实际调用，不能确认现在能答。HostYourAI 页面写明不在共享按 token 路由上，专用 GPU 需询价。 | 平台公开数据，尚未验证可调用 |
| C openai/gpt-oss-120b | Featherless 状态 `active`，页面标 FP8、上下文 128K。OpenRouter 公开列表有 `openai/gpt-oss-120b`。Hugging Face inference provider mapping 显示多家 live。 | 平台公开数据，尚未实际调用 |
| D Qwen/Qwen4-35B-A3B | Featherless 状态 `active`，量化覆盖为 BF16，页面标上下文 1024K。OpenRouter 公开列表有 `qwen/qwen4-35b-a3b`。 | 平台公开数据，尚未实际调用 |
| E google/gemma-4-E2B-it | Featherless 状态 `active`，页面标 BF16、上下文 32K、支持工具调用。 | 平台公开数据，尚未实际调用 |

## 能测与不能测

- 能先做：各可调用候选的 300 题文字评测。
- 有条件：工具沙箱，取决于该接口是否真正支持工具调用。Featherless 元数据里 E2B 标了支持工具调用；Cascade-3、GPT-OSS-120B、Qwen4 的该字段为 false。
- 不能靠在线接口完成：自托管吞吐、显存占用、并发，以及 LoRA 保存与恢复。负责人已说明现在还没有要开始训练。

## 时长

理论估算，未实测。跳过下载和装环境后，可调用模型的 300 题若并行发送，估计约 2 到 6 小时。Cascade-3 若当时仍不可调用，这一项要另找办法。

付费接口须负责人明确同意后才能开通或调用。
