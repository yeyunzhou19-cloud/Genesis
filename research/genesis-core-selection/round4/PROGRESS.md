# Genesis Round 4 Progress

Updated: 2026-12-28 23:42 Asia/Shanghai

## Done
- 360M T3 A/E/F seed 42 trained and evaluated. Commit 6438b69.
- Factor split B1 and Ev seed 42 trained and evaluated on hidden and legacy tests.

## Running
- Replication seed 43 group A started 23:39 via replicate_watcher. Then E/F seed 43 and seeds 44.
- Do not start duplicates.

## Later
- Gemma 4 12B feasibility after replication progress. BF16 weights are about 23.9 GB, so full fine-tune cannot fit in 8 GB. bitsandbytes was missing. No Gemma result yet.
