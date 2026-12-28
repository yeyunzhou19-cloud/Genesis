# Layer 7: post-training value check (plan only)

Status: design and CPU bookkeeping only. No training has been run for this comparison.
The 360M replication is using the 5060, so nothing here launches GPU work.

## Question

Does stricter data quality produce a student that generalises better, on a fresh hidden test?

## Arms

| Arm | Data | Rows available now (from results/grade_summary.json) |
|---|---|---|
| standard_data | round-2 group A, program reference answer only | 1000 (all graded B: answer only) |
| S_grade | rows graded S across groups A-F | 2175 row occurrences; groups overlap on the same questions |
| S_plus_A | rows graded S or A | 2175 (A = 0, no professional review recorded yet) |
| multi_teacher_distillation | round-2 group E, historically verified multi-teacher outputs | 1387 (S 399, B 984, D 3, F 1) |
| program_explanations | round-2 group F | 1000 (all S) |

The S arm pools rows from groups that reuse the same 1,000 questions, so before training it must be
reduced to one row per question (or matched by token budget) to avoid counting the same question twice.

## Controls

- Same student (SmolLM2-360M-Instruct first), same training recipe, same token budget as round 4.
- Seeds: at least 3 per arm (for example 47, 48, 49), none reused from the running replication.
- Fresh hidden test: generated after the arms are frozen, with a new seed, and checked by this engine
  for exact and near overlap with every arm.

## Measures

- Hidden-test accuracy by content, per task family, mean and spread across seeds.
- Compare each arm with standard_data; report differences with seed spread, not single runs.

## Decision rule

Keep a data rule (for example "S only") only if it beats standard_data across seeds on the fresh
hidden test. Otherwise record the negative result.

## Not done yet

- No arm has been trained.
- Professional review for grade A has not started.
- Token-budget matching for the S arm is not computed yet.
