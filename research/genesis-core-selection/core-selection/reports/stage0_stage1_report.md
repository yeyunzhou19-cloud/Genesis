# Genesis Core 阶段0/1 交付报告

> 日期：2026-12-29（Asia/Shanghai）  
> 分支：`research/genesis-core-benchmark-v1`  
> Base SHA：`be8fdbd243c5708d6b9f0949712ee501798054da`  
> 证据：无候选 GPU 实测能力分；能力相关回答一律 **暂定 / 尚未验证**。

## 1. 仓库与冲突核对

| 项 | 结果 |
| --- | --- |
| 原 checkout `/workspace/genesis` | 仍在 `research/genesis-core-selection` @ be8fdbd；仅 `?? experiments/s18/data/`；**未** switch/reset/stash |
| 本工作树 | `/workspace/genesis-core-benchmark-v1` |
| Round4 | 远端最新提交为 round4 指标；PROGRESS 曾标 seed43 Running；本任务未停止/重启/修改训练 |
| 本 box 训练进程 | 无 |
| main | 未修改、未推送 |

其他会话：近期提交集中在 genesis-core-selection 的 round3/4 与 hybrid 分支；**像有并行 Research 会话**，Core 分支此前不存在。

## 2. 候选核验（今日重取）

| ID | 仓库 | revision | 权重 | 许可 | gated |
| --- | --- | --- | --- | --- | --- |
| A | google/gemma-4-12B-it | 43c9d014… | 23.92 GB | Apache-2.0 | false |
| A-base | google/gemma-4-12B | 1a2c7729… | 23.92 GB | Apache-2.0 | false |
| B | nvidia/Nemotron-Labs-Cascade-3-30B-A3B | 382ac0c7… | 63.16 GB | OpenMDW-1.1 | false |
| C | openai/gpt-oss-120b | b5c939de… | ~65 GB HF MXFP4 | Apache-2.0 | false |
| D | Qwen/Qwen4-35B-A3B | c93e56b8… | 113.65 GB | Apache-2.0 | false |
| E | google/gemma-4-E2B-it | 4adf1574… | 10.25 GB | Apache-2.0 | false |

任务书中的三个官方仓库**均存在**；名称与路径正确。

## 3. 目前最值得优先测试的模型（暂定）

**`google/gemma-4-12B-it`（候选 A）**

理由（**审计/工程**，非能力实测）：

1. 主规格候选中权重最小（23.9GB），4090 级可做量化冒烟与部分评测。
2. Apache-2.0，base+it 齐全，后训练路径清晰。
3. transformers 生态成熟，`trust_remote_code=false`。
4. 同卡可顺带验证 E（Lite）。

**不是**最终 Core 选定。

## 4. 租卡建议（未消费）

| 项 | 建议 |
| --- | --- |
| 平台 | 共绩算力 suanli.cn（官网价）或 AutoDL（比价站） |
| GPU | RTX 4090 24GB |
| 时长 | 约 10 小时 |
| 预计费用 | ≈19–20 元 |
| 最坏预留 | 40–50 元 |
| 可完成 | A/E 加载冒烟、量化推理、适配层打通、quick60 子集、E 的 LoRA 保存恢复 |
| 来源 | suanli.cn/price/；gpuprice.cn AutoDL 4090 页（2026-12-29） |

## 5. 距选定 Core 仍缺的证据

1. 五候选真实加载与稳定性  
2. quick60 / 未来 300 题能力分  
3. 工具沙箱任务 A–E 真模型轨迹  
4. 并发 TTFT/吞吐  
5. 头部候选 LoRA/QLoRA 后训练  
6. 真实 tokens/s 校准成本模型  
7. Cascade Mamba 内核与国产硬件路径（不阻塞当前 NVIDIA 实验）

## 6. 十三问暂定回答（无实测则标明）

1. 原始综合能力最强？**尚未验证**  
2. 中文最强？**尚未验证**（审计偏好 D Qwen4 作对照）  
3. 自主决策最强？**尚未验证**  
4. Agent 完成率最高？**尚未验证**  
5. 编程最强？**尚未验证**（C/B/D 宣传向，未测）  
6. 最易后训练？**暂定 A/E**（工程成熟+体积；未测）  
7. 单位成本最低？**暂定 E，其次 A 量化**（理论估算）  
8. 最适合长期商业化？**暂定 A 或 D**（许可+生态；未测）  
9. 硬件供应依赖最小？**暂定 A/E 稠密+主流栈**；B 依赖 Mamba 内核风险更高  
10. 最适合 Genesis Core？**证据不足**；**暂定第一实测对象 A**  
11. 第二候选？**暂定 D 或 C**（待 60 题后）  
12. 是否多模型协作？**现阶段无必要强行多模型**；可用 E 作 Lite  
13. 多模型额外收益能否覆盖复杂度？**尚未验证**；默认先单主模型

### 角色建议（全部暂定）

| 角色 | 建议 | 依据标签 |
| --- | --- | --- |
| Genesis Core | 暂定 A（待测） | 审计 |
| Genesis Lite | E | 审计/成本 |
| Genesis Teacher | 待测；许可友好的强模型（可能 C 或外部 Apache/MIT） | 尚未验证 |
| Genesis Backup | E 或量化 A | 审计 |

## 7. CPU 测试结果

`python3 tests/test_core_selection_cpu.py` → **7 tests OK**（已实际执行）。
