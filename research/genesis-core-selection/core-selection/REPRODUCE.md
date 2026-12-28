# REPRODUCE

## 环境

- CPU box 即可跑测试；无需 GPU、无需下载权重。

```bash
cd /workspace/genesis-core-benchmark-v1/research/genesis-core-selection/core-selection
python3 tests/test_core_selection_cpu.py
python3 adapters/genesis_adapter.py
python3 cost-model/estimate.py --users 100 1000 --models A E | head
```

## 沙箱种子

```bash
python3 agent-sandbox/tasks/seed.py --root /tmp/genesis-sbx --task all
```

## 证据标签

每份结果文件应标明：已实际执行 / 模拟验证 / 静态代码审计 / 厂商公开数据 / 理论估算 / 尚未验证。
