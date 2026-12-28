# Genesis Data Engine v0.1

First working version of the Genesis data quality engine. It runs on CPU, reads the existing
round-2 / round-4 data without modifying it, and writes grades and audit counts to `results/`.

The historical verifiers (`research/genesis-core-selection/evaluation/verify.py` and
`round4/evaluation/verify2.py`) are **not changed**, so old scores stay as they were.

## Run

```bash
cd research/genesis-data-engine
python3 run_engine.py                          # writes results/
python3 -m unittest discover -s tests -v       # tests
```

Standard library only. No GPU, no network, no paid service.

## The known bug

The old content checker takes the last number in the answer. For

> 25 × 4 = 80，因为25加了三次，最终答案是100。

against reference 100 it returns "correct", because the last number is 100, even though
"25 × 4 = 80" is wrong.

The new engine reads the stated final answer (here 100, which is right) **and** recomputes every
equation in the text. It finds "25 × 4 = 80" is wrong, and it also sees the unchecked reasoning
"因为25加了三次". The row is graded **F** and cannot enter the highest-quality set.

## What each layer does now

| Layer | Status | What runs |
|---|---|---|
| 1 Source control | implemented (rules) | Classifies each row: program-generated verifiable (preferred), model-generated (only after verification), and hooks for textbooks / open datasets / web text. Missing or unknown licence -> quarantine. All current Genesis rows are CC0 self-constructed. |
| 2 Multi-teacher independent answers | implemented | Records each teacher's identity and stated answer for the same question across Qwen3-0.6B, Qwen2.5-0.5B-Instruct and SmolLM2-360M. Agreement is recorded, never treated as proof. |
| 3 Program verification | implemented for Genesis templates | Recomputes the answer from the question text alone (math add/sub/add3/mul, logic ordering, code output via a restricted AST interpreter with no exec, list reverse/sort), then compares with the stored reference and with the stated final answer. The final-answer reader does not fall back to "last number". Programming unit tests, general logic solving, SQL, tool calls, JSON schema, facts and planning are **hooks only, marked not_implemented**. |
| 4 Step verification | implemented for written steps | Recomputes every arithmetic equation (chains, ×, \times, LaTeX units, "x" as times, "equals", Chinese text). Checks "X is taller than Y", "A > B > C", "the tallest is X", "Reversed, it is ...". Flags a correct equation whose result contradicts the verified answer. Flags reasoning text it cannot check. Limits: free-text reasoning is only recognised through conservative patterns, so unusual wording is treated as unchecked (graded B, not S). |
| 5 Grades | implemented | S / A / B / C / D / F as defined by the user. A needs a professional review record; none exist, so A is 0. Answer-only rows with a verified answer are B (final-answer training only). A correct final answer with a wrong key step is F. Conflicting final answers in one text are D. |
| 6 Dedup and contamination | partly implemented | Implemented: exact duplicates of (question, completion), near-duplicate questions (character 5-gram Jaccard >= 0.9 within the same template), exact train/eval overlap with round-2 validation, round-2 test and round-4 hidden test, repeated question templates, answer leakage in the question, unclear licence, wrong teacher equations/answers. Marked **not_yet_checkable**: semantic near-duplicates/paraphrases, stale knowledge, meaning-level overlap with eval sets. "Near overlap" counts are character-similar questions that mostly share a template with different numbers; they are not confirmed contamination. |
| 7 Post-training value check | design + bookkeeping only | `LAYER7_VALUE_CHECK_PLAN.md` and arm sizes in `results/grade_summary.json`. No training was launched and no results are claimed. |

## Grades

- **S** answer and key steps independently verified
- **A** answer verified, explanation professionally reviewed
- **B** answer verified, explanation cannot be fully checked; final-answer training only
- **C** multi-teacher agreement without independent verification; pending review
- **D** disputed or insufficient; quarantine
- **F** confirmed wrong; exclude or keep as correction samples

## Files

- `gde/solvers.py` layer 3 recomputation
- `gde/answers.py` final-answer extraction
- `gde/steps.py` equation and claim checks
- `gde/reasoning.py` unchecked-reasoning detection
- `gde/engine.py` source classification, grading, agreement, dedup
- `run_engine.py` runs everything and writes `results/`
- `results/grade_summary.json` counts by grade
- `results/graded_*.jsonl` one audit record per row
- `results/RESULTS.md` plain summary
