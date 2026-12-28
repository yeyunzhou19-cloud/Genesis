# Genesis Round 4 Progress

Updated: 2026-12-28 ~16:30 (Asia/Shanghai)

## Status
- Branch tip before this update: `37f9f00`.
- SmolLM2-360M-Instruct tokenizer fixed; CUDA smoke OK (~715 MB).
- Patched `train_sft.py` with `use_kernels=False` (transformers 5.27 hub kernels need triton; fails on Windows otherwise).
- Pilot T3 training **in progress** on RTX 5060: groups A → E → F, seed 42, token budget 145288, bf16, batch1×accum8.
- At last poll: A ~50/2000 steps, ~2.06 s/it, GPU mem ~4411 MiB.

## Blocked
- None hard-blocked. copyFromBox previously needed approval; avoided via GitHub/HF downloads.

## Next
1. Finish A/E/F training.
2. Evaluate strict+content on hidden_test (and diagnostic legacy test if time).
3. Commit logs/metrics (no weights).
