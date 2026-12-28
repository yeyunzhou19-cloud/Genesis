# Genesis Round 4 Progress

Updated: 2026-12-28 (Asia/Shanghai)

## Now
- A seed42 T3 training on RTX 5060 (do not kill). Health at last light check: ~4.3 GB VRAM, python running, finals not written yet.
- Background job intended path: A → E → F.
- Prepared idempotent `scripts/continue_pilot_and_eval.ps1` for remaining train+eval if needed.
- Data confirmed: A 1000, E 1387/843, F 1000, hidden 600.

## After A/E/F + eval
- Commit metrics JSON only (no weights).
- Fill Chinese report.
- Start round5 from real numbers (multi-seed / capacity).

## Constraints
No paid GPU/API; no main; no weight upload; no invented results.
