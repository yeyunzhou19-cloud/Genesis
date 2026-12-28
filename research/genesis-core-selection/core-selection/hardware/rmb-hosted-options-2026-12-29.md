# 没有美元时的在线调用选项（2026-12-29）

负责人说没有美元。此前 Featherless 冒烟调用因余额 0 美元失败：GPT-OSS-120B、Qwen4-35B-A3B、Gemma 4 E2B-it 返回 HTTP 402；Cascade-3 返回 HTTP 400 `model_not_deployed`。本次只核对公开目录和付款说明，没有充值，没有发出新的模型请求，没有产生费用。

## 付款

- Featherless 官方账单说明（https://featherless.ai/docs/billing ，页面标注 2026-11-13 编辑）写明支持信用卡和借记卡、Google Pay、Apple Pay、微信支付、支付宝，以及 Link。可用方式以结账页显示为准。按量付费最低充值 5 美元等值。因此没有美元不等于不能给已保存密钥的 Featherless 账户充值。
- OpenRouter 官方 FAQ 写明接受主流信用卡、支付宝和 USDC。支付宝出现在账单国家为美国、中国、香港、日本、新加坡或台湾，且未开启发票的结账页。
- PPIO 文档写明在线充值支持支付宝扫码，最低充值 10 元。新用户代金券说明写明可用于抵扣大模型 API 服务费用。登录页写明新用户注册立得 5 元免费额度。是否已发放、能否覆盖 Qwen4，尚未用账户核实。
- 阿里云百炼 / 千问AI平台的 Qwen4-35B-A3B 价格以人民币标价。千问AI平台说明新用户完成实名认证后，北京地域部分模型会获得免费额度；Qwen4 是否在免费额度内，以权益页为准，尚未核实。
- NanoGPT 官方付款说明只列加密货币和通过 Stripe 的银行卡，没有支付宝。

## 候选模型

| 候选 | 人民币或支付宝路径 | 证据 |
| --- | --- | --- |
| D Qwen/Qwen4-35B-A3B | PPIO 公开模型列表状态可用，标价输入 0.4、输出 2.4，与百炼北京原价一致，按人民币理解。百炼文档列出 `qwen4-35b-a3b`，北京输入 0.4 元、输出 2.4 元每百万 tokens。OpenRouter 公开列表有 `qwen/qwen4-35b-a3b`。Featherless 仍列出该模型，可用支付宝充值。 | 平台公开目录和文档，尚未实际调用 |
| C openai/gpt-oss-120b | OpenRouter 公开列表有该模型，可用支付宝。Featherless 仍列出该模型。PPIO 公开列表 60 个模型中没有它。硅基流动中国站公开模型接口 86 个模型中没有它。百炼当前文本生成目录没有它。 | 平台公开目录，尚未实际调用 |
| E google/gemma-4-E2B-it | Featherless 公开列表仍有该模型，可用支付宝充值。OpenRouter 公开列表没有它。PPIO 和硅基流动中国站公开列表没有它。魔搭模型资料 `SupportApiInference` 为 false。 | 平台公开目录，尚未实际调用 |
| A google/gemma-4-12B-it | NanoGPT 公开列表仍有 `gemma-4-12b-it`，但 NanoGPT 未列出支付宝。OpenRouter 该模型接口返回 404。硅基流动中国站公开列表没有它。魔搭模型资料 `SupportApiInference` 为 false。models.dev 仍把 SiliconFlow 列为供应方，但中国站公开列表未出现，不能当作现在可调用。 | 平台公开目录，尚未实际调用 |
| B nvidia/Nemotron-Labs-Cascade-3-30B-A3B | 此前 Featherless 实际调用返回不可用于推理。OpenRouter 该模型接口返回 404。没有找到可用的人民币在线调用入口。 | 先前实际调用失败；其余为公开目录 |

魔搭公开推理模型列表包含 `Qwen/Qwen4-35B-A3B`，但该模型资料的 `SupportApiInference` 为 false，因此不把魔搭当作已确认的免费调用入口。

## 建议顺序

1. 先在 Featherless 结账页看是否出现支付宝或微信。若出现，用人民币充按量额度，即可继续测 C、D、E。
2. 若 Featherless 结账没有支付宝，D 改走 PPIO 或百炼；C 改走 OpenRouter 支付宝。
3. A 和 B 仍没有已确认的人民币在线入口。不要把未调用的候选记成分数。

在线调用仍不能测量自托管速度、显存、并发和后训练。
