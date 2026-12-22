# Genesis · 起源

Genesis 研究固定参数规模下，增加内部计算、动态分配步数和外部记忆能否改善预测与检索。当前使用小型神经模型开展可复现实验。

**[进入 v0.1 研究分支，查看安装方法、源码和 S1–S26 实验报告](https://github.com/yeyunzhou19-cloud/Genesis/tree/research/genesis-v0.1)**

```bash
git clone --branch research/genesis-v0.1 https://github.com/yeyunzhou19-cloud/Genesis.git
cd Genesis
```

## 研究入口

| 内容 | 位置 |
|---|---|
| 可恢复训练、GRU、外部记忆与轻量决策器 | [公共 Python 包](https://github.com/yeyunzhou19-cloud/Genesis/tree/research/genesis-v0.1/src/genesis) |
| 复现实验与决策开销 | [GRU 基准](https://github.com/yeyunzhou19-cloud/Genesis/tree/research/genesis-v0.1/benchmarks) |
| 有限记忆、知识保留与延迟纠错 | [S26](https://github.com/yeyunzhou19-cloud/Genesis/tree/research/genesis-v0.1/experiments/s26) |
| 截至 S25 的历史快照 | [备份分支](https://github.com/yeyunzhou19-cloud/Genesis/tree/backup/genesis-s25-ff5c855) |
| 从 S18 分出的另一套 S19 语料覆盖、记忆写入和递归计算实验 | [独立研究分支](https://github.com/yeyunzhou19-cloud/Genesis/tree/research/genesis-s19-coverage) |

两条研究路线的 S19 文件和数据划分不同。复核结果时，请在对应分支内使用同一套脚本、权重和校验清单。
