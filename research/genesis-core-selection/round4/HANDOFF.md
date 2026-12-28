# Round4 Handoff

## Repo
- Branch: research/genesis-core-selection (or research/genesis-round4-distillation if concurrent edits)
- Base known good: 5da575c

## Windows workspace
- X:\Genesis-round4
- uv: X:\Genesis-round4\tools\uv\uv.exe
- venv: X:\Genesis-round4\.venv
- Python 3.12.16 via uv
- torch: installed (cu128 index attempted)
- transformers/trl: may still need install (was interrupted waiting for approval)

## First acceptance still required
1. Verified full-parameter fine-tune (T3)
2. Teacher-distillation SFT run
3. Reference-answer SFT run
Fair comparison + commit evidence.

## Do not
- request_smart_mode_approval before an actual Auto-review block
- rent GPUs / paid APIs
- compare Round3 frozen-head accuracies to Round2/4 full FT
