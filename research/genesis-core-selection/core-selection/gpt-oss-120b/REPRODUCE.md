# REPRODUCE — gpt-oss-120b baseline tooling

## CPU（本 box）

```bash
cd /workspace/genesis-gpt-oss-120b-baseline/research/genesis-core-selection/core-selection
python3 -m unittest discover -s tests -v
python3 gpt-oss-120b/tools/detect_hardware.py --machine-label box --disk-path /workspace --out gpt-oss-120b/evidence/hardware-box.json
python3 gpt-oss-120b/tools/deploy_gpt_oss_120b.py --machine-label box --out gpt-oss-120b/evidence/deploy-plan-box.json
python3 gpt-oss-120b/tools/posttrain_compat_check.py --out gpt-oss-120b/evidence/posttrain-compat-checklist.json
DRY_RUN=1 bash inference/run_openai_server.sh
python3 inference/run_real_eval.py --suite quick60 --simulate --limit 3 --out-dir gpt-oss-120b/evidence/sim-quick60
```

## GPU 主机（尚未在本环境执行）

1. 确认磁盘 ≥ 权重 65GB + ≥10GB 余量，多卡按 TP。
2. 安装匹配 CUDA 的 PyTorch 与 vLLM。
3. `DRY_RUN=0` 启动服务或按 deploy 计划命令。
4. `curl /v1/models` 健康检查后跑真实 Quick60（不要 --simulate）。
