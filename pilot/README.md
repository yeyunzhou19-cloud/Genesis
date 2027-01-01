# Genesis 0.1 单卡实验

目标是验证 Cascade 3 30B 的 BF16 注意力 LoRA。仅用于隔离实验。未实测该检查点的 Transformers 支持、显存或吞吐。不要把私有数据、密钥、权重放进公开仓库。训练和评测均使用同一底座快照和聊天模板，关闭思考。请检查原始模板的终止 token 与训练标签是否一致。

## 在仓库的 pilot 目录执行

先用 Python 3.11+ 运行 python3 -m unittest -v。准备独立、获准使用的 UTF-8 JSONL 文件，每行含 prompt 和 answer 字符串，或 messages 对话数组。只监督最后一个回答。手工按来源及语义分组隔离，程序仅检查规范化用户轮次完全重复。至少 10 条训练样本，另备留出样本。不会自动导入或批准任何候选库。

```bash
set -e
export BASE=/data/base TRAIN=/data/train.jsonl TEST=/data/test.jsonl RUN=/data/run01
python3 model.py check "$TRAIN" "$TEST" "$RUN"
# 在模型卡核对来源并将 REV 设为审核过的完整提交 SHA。BASE 首次应为空，RUN 必须不存在。
bash setup.sh
STEPS=10 bash train.sh
bash evaluate.sh
# 手动审核 BASE/scripts/nano_v3_reasoning_parser.py 后设置 PARSER_SHA256
bash deploy.sh
```

[模型卡](https://huggingface.co/nvidia/Nemotron-Labs-Cascade-3-30B-A3B) 提供推理配置。需 Linux、CUDA 驱动及网络访问，预留底座、合并副本和缓存空间。两个虚拟环境分别保留版本清单。首次安装版本未锁定。训练输出步号、损失、累计秒数、峰值分配字节。遇到模型类不支持、显存不足或无梯度应停止计费并保留日志。每 100 步保存适配器，不含优化器恢复。评测比较逐样本平均损失，须另做盲测和通用能力回归。部署会合并权重，重跑训练必须换新 RUN。推理只监听本机 8000。

## 内测权限

另一终端在 pilot 目录执行。每个用户单独签发，重复签发会撤销旧密钥，额度按放行请求计算，后端失败也计数。

```bash
export ACCESS_DB=/data/access.db
python3 access.py grant tester01 20 86400
python3 access.py serve
```

通过受信任的 SSH 隧道转发本机 8080。客户端向 /v1/chat/completions 发送带 Bearer 密钥的 POST JSON，使用 messages 数组。仅串行非流式，最多生成 512 token。不要开放公网。未接支付、LQT、生产鉴权或自动关机。结束后在云平台停止实例并核对存储计费。
