# 改走在线调用（2026-12-29）

负责人决定：走在线调用别人已经部署好的模型。原因是现在只是测试，还没有要开始训练。

已准备 `inference/run_hosted_full300.py`。默认 dry-run，不联网。真实调用需要 `--live`、`GENESIS_ALLOW_PAID_API=yes`，以及对应密钥。

dry-run 已执行：A 走 NanoGPT，C/D/E 走 Featherless，各构造 2 道题的请求。B 因 Featherless 状态为 not_deployed 被跳过。带 `--live` 但未授权时，脚本拒绝发送。

尚未注册任何在线接口，尚未调用模型，尚未产生费用。保险箱里没有这些接口的密钥。

在线调用只覆盖答题测试。自托管速度、显存、并发和后训练不在这一步。
