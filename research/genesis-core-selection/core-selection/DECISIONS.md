# 决策记录（DECISIONS）

## D0 — 2026-12-29：分支与范围

- 基于 `origin/research/genesis-core-selection` @ `be8fdbd` 建 `research/genesis-core-benchmark-v1`。
- 仅新增 `research/genesis-core-selection/core-selection/`。
- 不碰 Round4 训练、不改 main、不争抢本机 GPU。

## D1 — 正式候选五席

- A/B/C 为任务书三候选（当日 HF 核验通过）。
- 新增 D `Qwen/Qwen4-35B-A3B`：中文生态 + Apache + MoE 成本对照。
- 新增 E `google/gemma-4-E2B-it`：低成本 Lite/备用对照。
- DeepSeek/GLM Flash 因体积过大不进本轮正式席。

## D2 — 评分锁定

- 锁定 `evaluators/scoring_scheme_v1.json` **早于**任何候选能力实测。

## D3 — 首测优先级（暂定，基于审计非实测）

- **优先租卡实测：A Gemma 4 12B-it**（体积最小的主规格、Apache、框架成熟、可顺带验证 E）。
