# Genesis Round 4 Progress

Updated: 2026-12-28 (Asia/Shanghai)

## Status
- Base commit: `5da575c` on `research/genesis-core-selection`.
- Written: `research/open-source-audit.md`, `research/reuse-manifest.json`, `audit/previous-rounds-audit.md`.
- Windows `X:\\Genesis-round4`: uv + Python 3.12.16 + venv; **torch installed**. transformers/trl install may be incomplete — last shell to finish HF stack + CUDA smoke was cancelled waiting for owner approval while user sleeps.
- Box: no GPU. Code/docs/commits continue on box.

## Blocked / waiting on owner
- Finish Windows: install transformers/datasets/accelerate/trl/peft; CUDA matmul smoke; download models; GPU train.
- Do **not** pre-raise approval cards. Retry only if Auto-review blocks an already-authorized action.

## Evidence already checked on box
- train/val/test input overlap = 0; sample_id overlap = 0.
- Round2 B vs C identical completions: 885/1000.
- TRL HEAD `5adc89a...`: SFTTrainer, DistillationTrainer (`trl/trainer/distillation_*.py`), GKD under `trl/experimental/gkd/`.

## Next (box, no click)
1. GPU-ready `train_sft.py` / `evaluate.py` / configs / hidden-test builder.
2. Commit round4 scaffold to research branch.
3. When Windows shell works again: HF install, model download, stage-1 A vs teacher full-FT on 5060.
