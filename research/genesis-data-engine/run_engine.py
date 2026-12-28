#!/usr/bin/env python3
"""Run Genesis Data Engine v0.1 on the existing round-2 / round-4 group data and teacher files.

CPU only. Reads existing data, never modifies it. Writes results/ under this folder.

Usage: python3 run_engine.py
"""
import hashlib
import json
import os
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from gde.engine import (ENGINE_VERSION, GRADES, LAYER6_NOT_YET_CHECKABLE, check_row, classify_source,  # noqa: E402
                        dedup_and_contamination, eligible_uses, grade_row, teacher_agreement)
from gde.solvers import DOMAIN_COVERAGE  # noqa: E402

SEL = os.path.join(HERE, "..", "genesis-core-selection")
R2 = os.path.join(SEL, "round2")

DATASETS = {
    "round2_group_A": (os.path.join(R2, "datasets/groups/group_A.jsonl"), "completion"),
    "round2_group_B": (os.path.join(R2, "datasets/groups/group_B.jsonl"), "completion"),
    "round2_group_C": (os.path.join(R2, "datasets/groups/group_C.jsonl"), "completion"),
    "round2_group_D": (os.path.join(R2, "datasets/groups/group_D.jsonl"), "completion"),
    "round2_group_E": (os.path.join(R2, "datasets/groups/group_E.jsonl"), "completion"),
    "round2_group_F": (os.path.join(R2, "datasets/groups/group_F.jsonl"), "completion"),
    "teacher_qwen3_0.6b_train": (os.path.join(SEL, "datasets/teacher_qwen3_0.6b/train.teacher.jsonl"), "teacher_output"),
    "teacher_qwen2.5_0.5b_train": (os.path.join(R2, "experiments/teachers/teacher2_qwen25_05b.train.jsonl"), "teacher_output"),
    "teacher_smollm2_360m_train": (os.path.join(R2, "experiments/teachers/teacher2_smollm2_360m.train.jsonl"), "teacher_output"),
}
TEACHER_FILES = ["teacher_qwen3_0.6b_train", "teacher_qwen2.5_0.5b_train", "teacher_smollm2_360m_train"]
EVAL_SETS = {
    "round2_validation": os.path.join(R2, "datasets/validation.inputs.jsonl"),
    "round2_test": os.path.join(R2, "datasets/test.inputs.jsonl"),
    "round4_hidden_test": os.path.join(SEL, "round4/datasets/hidden_test.jsonl"),
}
FACTOR = {k: os.path.join(SEL, f"round4/experiments/factor_split/data/{k}.jsonl") for k in ["A0", "B1", "E1", "Ev", "F1"]}


def read_jsonl(p):
    with open(p) as f:
        return [json.loads(l) for l in f if l.strip()]


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def main():
    out_dir = os.path.join(HERE, "results")
    os.makedirs(out_dir, exist_ok=True)
    eval_sets = {k: [r["input"] for r in read_jsonl(p)] for k, p in EVAL_SETS.items()}

    # layer 3 sanity: every stored reference in train/eval inputs must match recomputation
    ref_check = {}
    for name, p in [("round2_train", os.path.join(R2, "datasets/train.inputs.jsonl"))] + list(EVAL_SETS.items()):
        rows = read_jsonl(p)
        from gde.solvers import recompute, normalize_answer
        ok = sum(1 for r in rows if recompute(r["task_category"], r["input"])["status"] == "recomputed"
                 and normalize_answer(recompute(r["task_category"], r["input"])["answer"], r["task_category"])
                 == normalize_answer(r["reference_answer"], r["task_category"]))
        ref_check[name] = {"rows": len(rows), "stored_reference_matches_recomputation": ok, "sha256": sha(p)}

    # layer 2: teacher agreement across the three teacher files on the same training questions
    by_id = defaultdict(list)
    for tname in TEACHER_FILES:
        for r in read_jsonl(DATASETS[tname][0]):
            by_id[r["sample_id"]].append((r["teacher_model"], r.get("teacher_output"), r["task_category"], r["input"]))
    agreement = teacher_agreement(by_id)
    agree_summary = {
        "teachers": TEACHER_FILES,
        "questions": len(agreement),
        "questions_all_teachers_agree": sum(1 for a in agreement.values() if a["all_agree"]),
        "questions_at_least_two_agree": sum(1 for a in agreement.values() if a["agreeing_teachers"] >= 2),
        "questions_at_least_two_agree_on_wrong_answer": sum(
            1 for a in agreement.values() if a["agreeing_teachers"] >= 2 and a["majority_matches_verified"] is False),
        "questions_all_agree_on_wrong_answer": sum(
            1 for a in agreement.values() if a["all_agree"] and a["majority_matches_verified"] is False),
        "note": "Agreement between teachers is recorded but never treated as proof of correctness.",
    }

    summary = {"engine": ENGINE_VERSION, "grades_definition": GRADES, "layer3_reference_recomputation": ref_check,
               "layer3_domain_coverage": DOMAIN_COVERAGE, "layer2_teacher_agreement": agree_summary,
               "layer6_not_yet_checkable": LAYER6_NOT_YET_CHECKABLE, "datasets": {}}
    graded_rows = {}
    for name, (path, key) in DATASETS.items():
        rows = read_jsonl(path)
        l6, templates = dedup_and_contamination(rows, key, eval_sets)
        grades = Counter()
        by_task = defaultdict(Counter)
        by_source = defaultdict(Counter)
        src_classes = Counter()
        step_status = Counter()
        answer_status = Counter()
        flags = Counter()
        old_vs_new = Counter()
        out_rows = []
        for i, r in enumerate(rows):
            src = classify_source(r)
            chk = check_row(r, key)
            ag = agreement.get(r["sample_id"]) if name in TEACHER_FILES or r.get("teacher_model") else None
            grade, reasons = grade_row(chk, src, ag)
            grades[grade] += 1
            by_task[r["task_category"]][grade] += 1
            by_source[r.get("teacher_model") or r.get("target_source") or r.get("source") or "unknown"][grade] += 1
            src_classes[src["source_class"]] += 1
            step_status[chk["step_status"]] += 1
            answer_status[chk["answer_status"]] += 1
            f6 = l6[i]
            if f6["exact_duplicate_of"] is not None:
                flags["exact_duplicate_rows"] += 1
            if f6["near_duplicate_of"] is not None:
                flags["near_duplicate_question_rows"] += 1
            if f6["eval_overlap_exact"]:
                flags["train_eval_exact_overlap_rows"] += 1
            if f6["eval_overlap_near"]:
                flags["train_eval_near_overlap_rows"] += 1
            if f6["answer_leakage_in_question"]:
                flags["answer_leakage_rows"] += 1
            if not f6["license_clear"]:
                flags["unclear_license_rows"] += 1
            if chk["wrong_equations"]:
                flags["rows_with_wrong_equation"] += 1
            if chk["wrong_equations"] and chk["answer_status"] == "correct":
                flags["rows_wrong_equation_but_correct_final_answer"] += 1
            if chk["answer_conflict"]:
                flags["rows_with_conflicting_final_answers"] += 1
            if chk["stored_reference_matches_recomputation"] is False:
                flags["stored_reference_mismatch"] += 1
            if r.get("teacher_model") and chk["answer_status"] != "correct":
                flags["wrong_or_unverified_teacher_rows"] += 1
            old = r.get("verification_result")
            if old is not None:
                old_vs_new[(old, grade)] += 1
            uses = eligible_uses(grade)
            # layer 6 exclusions from the highest-quality pool
            if f6["exact_duplicate_of"] is not None or f6["eval_overlap_exact"]:
                uses["highest_quality_pool"] = False
            out_rows.append({
                "dataset": name, "row_index": i, "sample_id": r["sample_id"], "task_category": r["task_category"],
                "teacher_model": r.get("teacher_model"), "grade": grade, "grade_reasons": reasons, "uses": uses,
                "layer1_source": src,
                "layer2_agreement": ({k: ag[k] for k in ("agreeing_teachers", "all_agree", "majority_matches_verified")}
                                     if ag else None),
                "layer3_answer_status": chk["answer_status"], "stated_answer": chk["stated_answer"],
                "verified_answer": chk["verified_answer"], "answer_method": chk["answer_method"],
                "layer4_step_status": chk["step_status"],
                "equations": [{k: e[k] for k in ("equation", "correct", "values")} for e in chk["equations"]],
                "claim_checks": chk["claim_checks"], "contradictions": chk["contradictions"],
                "unchecked_reasoning": chk["unchecked_reasoning"],
                "layer6": {k: f6[k] for k in ("exact_duplicate_of", "near_duplicate_of", "same_question_rows",
                                             "eval_overlap_exact", "eval_overlap_near", "template_count",
                                             "answer_leakage_in_question", "license_clear")},
                "historical_verification_result": old,
            })
        graded_rows[name] = out_rows
        with open(os.path.join(out_dir, f"graded_{name}.jsonl"), "w") as f:
            for x in out_rows:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")
        top_templates = templates.most_common(3)
        summary["datasets"][name] = {
            "path": os.path.relpath(path, os.path.join(HERE, "..")),
            "sha256": sha(path),
            "rows": len(rows),
            "questions": len({r["sample_id"] for r in rows}),
            "grades": {g: grades.get(g, 0) for g in "SABCDF"},
            "grades_by_task": {t: {g: c.get(g, 0) for g in "SABCDF"} for t, c in sorted(by_task.items())},
            "grades_by_source": {t: {g: c.get(g, 0) for g in "SABCDF"} for t, c in sorted(by_source.items())},
            "layer1_source_classes": dict(src_classes),
            "layer3_answer_status": dict(answer_status),
            "layer4_step_status": dict(step_status),
            "layer6_flags": dict(flags),
            "layer6_distinct_question_templates": len(templates),
            "layer6_top_templates": [{"template": t, "rows": n} for t, n in top_templates],
            "highest_quality_pool_rows": sum(1 for x in out_rows if x["uses"]["highest_quality_pool"]),
            "historical_verification_vs_new_grade": {f"{a} -> {b}": n for (a, b), n in sorted(old_vs_new.items())},
        }

    # round-4 factor-split files: confirm they are copies / subsets of round-2 groups
    fac = {}
    for k, p in FACTOR.items():
        rows = read_jsonl(p)
        fac[k] = {"rows": len(rows), "sha256": sha(p)}
    for k, g in [("A0", "round2_group_A"), ("B1", "round2_group_B"), ("E1", "round2_group_E"), ("F1", "round2_group_F")]:
        fac[k]["identical_to"] = g if fac[k]["sha256"] == summary["datasets"][g]["sha256"] else None
    ev = read_jsonl(FACTOR["Ev"])
    e_rows = {(x["sample_id"], x.get("teacher_model"), x["completion"]) for x in read_jsonl(DATASETS["round2_group_E"][0])}
    fac["Ev"]["rows_found_in_group_E"] = sum((x["sample_id"], x.get("teacher_model"), x["completion"]) in e_rows for x in ev)
    ev_grades = Counter()
    e_grade = {(x["sample_id"], x["teacher_model"]): x["grade"] for x in graded_rows["round2_group_E"]}
    for x in ev:
        ev_grades[e_grade.get((x["sample_id"], x.get("teacher_model")), "?")] += 1
    fac["Ev"]["grades_from_group_E"] = {g: ev_grades.get(g, 0) for g in "SABCDF"}
    summary["round4_factor_split"] = fac

    # ---------------- layer 7: CPU bookkeeping for the post-training value comparison (no training)
    pool = defaultdict(list)
    for name in ["round2_group_A", "round2_group_B", "round2_group_C", "round2_group_D", "round2_group_E", "round2_group_F"]:
        for x in graded_rows[name]:
            pool[name].append(x)
    arms = {
        "standard_data": {"definition": "round-2 group A: program reference answer only",
                          "rows": len(pool["round2_group_A"]),
                          "grade_mix": dict(Counter(x["grade"] for x in pool["round2_group_A"]))},
        "S_grade": {"definition": "rows graded S across round-2 groups A-F (answer and key steps verified)",
                    "rows": sum(1 for n in pool for x in pool[n] if x["grade"] == "S"),
                    "by_group": {n: sum(1 for x in pool[n] if x["grade"] == "S") for n in pool}},
        "S_plus_A": {"definition": "rows graded S or A; A requires professional review, none recorded yet",
                     "rows": sum(1 for n in pool for x in pool[n] if x["grade"] in ("S", "A"))},
        "multi_teacher_distillation": {"definition": "round-2 group E: verified multi-teacher outputs (historical filter)",
                                       "rows": len(pool["round2_group_E"]),
                                       "grade_mix": dict(Counter(x["grade"] for x in pool["round2_group_E"]))},
        "program_explanations": {"definition": "round-2 group F: program explanation + reference answer",
                                 "rows": len(pool["round2_group_F"]),
                                 "grade_mix": dict(Counter(x["grade"] for x in pool["round2_group_F"]))},
    }
    summary["layer7_value_check_bookkeeping"] = {
        "status": "design only; no training launched; no results exist",
        "arms": arms,
        "plan": "see LAYER7_VALUE_CHECK_PLAN.md",
    }
    with open(os.path.join(out_dir, "grade_summary.json"), "w") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    for name, d in summary["datasets"].items():
        print(name, d["rows"], d["grades"], "HQ pool", d["highest_quality_pool_rows"])
    print(json.dumps(agree_summary, ensure_ascii=False))
    print(json.dumps(fac, ensure_ascii=False))


if __name__ == "__main__":
    main()
