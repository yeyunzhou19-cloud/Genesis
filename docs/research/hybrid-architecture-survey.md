# 设计决策与待证假设

[逐文件证据](open-source-reuse-matrix.md) 与 experiments/h0/sources.sha256 定位已查实现。论文仅核对原始摘要及设计方向，未复现外部跑分。

- H1 用 [因果解码](https://arxiv.org/abs/1706.03762)、[RMSNorm](https://arxiv.org/abs/1910.07467)、[旋转位置](https://arxiv.org/abs/2104.09864)、SwiGLU、共享词表和原生 SDPA。MHA 起步，[GQA](https://arxiv.org/abs/2305.13245) 只作可选结构。旧 ticks 把空向量插在字符之间，会改变位置与注意力掩码，故不复用。
- H2 优先核对 [Mamba](https://arxiv.org/abs/2312.00752) 与 [SSD](https://arxiv.org/abs/2405.21060) 的输入依赖状态传播和分块计算，比较卷积与 SSM 缓存成本。同一输出形状不保证整段与增量一致。[Jamba](https://arxiv.org/abs/2403.19887)、[Nemotron-H](https://arxiv.org/abs/2504.03624) 给出实际混合训练先例，Zamba2 引入共享层变量，均不能直接外推至 30M。
- [Gated DeltaNet](https://arxiv.org/abs/2412.06464) 用门控与 delta 更新，KDA 另用细粒度门控。[RetNet](https://arxiv.org/abs/2307.08621)、RWKV、[xLSTM](https://arxiv.org/abs/2405.04517) 各有不同状态接口。暂无 Genesis 同预算实测胜者。
- H3 以 [Universal Transformer](https://arxiv.org/abs/1807.03819) 式共享权重循环为额外计算对照，[CTM](https://arxiv.org/abs/2505.05522) 比较层后、层间和门控残差。跟踪神经元历史、同步向量方差、分步梯度与延迟。先训练推理均 1 或均 2，再考虑 4/8。S41 仅排除给该冻结单步模型直接加零向量的收益。
- H4 仅组合已展示独立增益的模块。后续模型规模和参数配比无预定结论。外部记忆与 Verifier 保持独立。RSI 只保留设计边界，候选不能写入生产权重、调整标准或预算，未来需隔离、独立评估、人工批准与可回滚版本。
