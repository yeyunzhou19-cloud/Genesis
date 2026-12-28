"""Genesis Data Engine v0.1: runs the seven layers on Genesis training rows.

Layer status in v0.1 (see README.md for details):
  1 source control ............ implemented (rule-based classification + licence check)
  2 multi-teacher answers ..... implemented (teacher identity, agreement; agreement is never proof)
  3 program verification ...... implemented for the Genesis math / code-output / logic / list templates;
                                other domains are hooks marked not_implemented
  4 step verification ......... implemented for arithmetic equations, ordering claims, list claims,
                                consistency with the verified result, and detection of unchecked reasoning
  5 grading S/A/B/C/D/F ....... implemented (A needs a professional review record; none exist yet)
  6 dedup / contamination ..... implemented: exact duplicates, near duplicates, train/eval overlap,
                                repeated templates, answer leakage, licence; stale knowledge and
                                semantic near-duplicates are marked not_yet_checkable
  7 post-training value check . design + CPU bookkeeping only; no training is launched
"""
import hashlib
import json
import re
from collections import Counter, defaultdict

from .answers import extract_final_answer, numeric_task
from .reasoning import unchecked_segments
from .solvers import normalize_answer, recompute
from .steps import check_list_claims, check_logic_claims, extract_equations

ENGINE_VERSION = "genesis-data-engine-v0.1"

GRADES = {
    "S": "answer and key steps independently verified",
    "A": "answer verified, explanation professionally reviewed",
    "B": "answer verified, explanation cannot be fully checked; final-answer training only",
    "C": "multi-teacher agreement without independent verification; pending review",
    "D": "disputed or insufficient; quarantine",
    "F": "confirmed wrong; exclude or keep as correction samples",
}


# ------------------------------------------------------------------ layer 1
def classify_source(row):
    ts = row.get("target_source")
    teacher = row.get("teacher_model")
    src = row.get("source")
    lic = row.get("license")
    if ts in ("program_reference_answer", "program_reference_answer+program_explanation") or (
            teacher is None and ts is None and (src or "").startswith("genesis")):
        cls, policy = "program_generated_verifiable", "preferred"
    elif teacher or (ts or "").startswith("teacher"):
        cls, policy = "model_generated", "use_only_after_verification"
    elif (src or "").startswith("textbook"):
        cls, policy = "authorized_textbook_or_verified_kb", "preferred"
    elif (src or "").startswith("open_dataset"):
        cls, policy = "open_dataset", "use_after_review"
    elif (src or "").startswith("web"):
        cls, policy = "ordinary_web_text", "strict_filter"
    else:
        cls, policy = "unknown", "quarantine"
    lic_ok = bool(lic) and str(lic).upper().startswith(("CC0", "CC-BY", "MIT", "APACHE"))
    if not lic_ok:
        policy = "quarantine"
    return {"source_class": cls, "source_policy": policy, "license": lic,
            "license_status": "clear" if lic_ok else "unclear_or_missing",
            "target_source": ts, "generator": src}


# ------------------------------------------------------------------ layer 3 + 4 for one row
def check_row(row, text_key="completion"):
    task = row["task_category"]
    question = row.get("input", "")
    text = row.get(text_key) or ""
    stored_ref = row.get("reference_answer")

    rc = recompute(task, question)
    verified = normalize_answer(rc["answer"], task) if rc["status"] == "recomputed" else None
    ref_norm = normalize_answer(stored_ref, task) if stored_ref is not None else None
    reference_matches = (verified == ref_norm) if verified is not None and ref_norm is not None else None

    fa = extract_final_answer(text, task)
    stated = fa["answer"]
    if verified is None:
        answer_status = "not_independently_verifiable"
    elif fa["conflict"]:
        answer_status = "conflicting_final_answers"
    elif stated is None:
        answer_status = "no_answer_found"
    elif stated == verified:
        answer_status = "correct"
    else:
        answer_status = "wrong"

    eqs = extract_equations(text)
    claims = check_logic_claims(text, question, task) + check_list_claims(text, question, task)
    wrong_eqs = [e for e in eqs if not e["correct"]]
    wrong_claims = [c for c in claims if not c["correct"]]

    contradictions = []
    if verified is not None and numeric_task(task) and re.fullmatch(r"-?\d+", verified or ""):
        qnums = set(re.findall(r"\d+", question))
        for e in eqs:
            if not e["correct"]:
                continue
            ops = set(e.get("operands", [])[:-1]) if len(e.get("operands", [])) > 1 else set()
            if e["result"] != verified and ops and ops <= qnums:
                contradictions.append({"equation": e["equation"], "result": e["result"], "verified_answer": verified})
        # a correct equation whose result equals the verified answer is consistent; nothing to add
    unchecked = unchecked_segments(text, question, task)
    checked_steps = len(eqs) + len(claims)
    if wrong_eqs or wrong_claims:
        step_status = "wrong_step"
    elif contradictions:
        step_status = "contradicts_verified_result"
    elif checked_steps == 0 and not unchecked:
        step_status = "no_reasoning_answer_only"
    elif unchecked:
        step_status = "partly_or_fully_unchecked"
    else:
        step_status = "all_steps_checked"

    return {
        "recompute_status": rc["status"],
        "verified_answer": verified,
        "stored_reference": stored_ref,
        "stored_reference_matches_recomputation": reference_matches,
        "stated_answer": stated,
        "answer_method": fa["method"],
        "answer_claims": fa["claims"],
        "answer_conflict": fa["conflict"],
        "answer_status": answer_status,
        "equations": eqs,
        "claim_checks": claims,
        "wrong_equations": wrong_eqs,
        "wrong_claims": wrong_claims,
        "contradictions": contradictions,
        "checked_steps": checked_steps,
        "unchecked_reasoning": unchecked,
        "step_status": step_status,
    }


# ------------------------------------------------------------------ layer 5
def grade_row(chk, source, agreement, professional_review=False):
    reasons = []
    a = chk["answer_status"]
    if chk["stored_reference_matches_recomputation"] is False:
        return "D", ["stored reference disagrees with independent recomputation"]
    if a == "wrong":
        return "F", ["stated final answer differs from the independently verified answer"]
    if chk["wrong_equations"] or chk["wrong_claims"]:
        why = ["wrong key step: " + "; ".join(e["equation"] for e in chk["wrong_equations"])] if chk["wrong_equations"] else []
        why += ["wrong claim: " + "; ".join(c["claim"] for c in chk["wrong_claims"])] if chk["wrong_claims"] else []
        if a == "correct":
            why.append("final answer is correct but a key step is wrong")
        return "F", why
    if chk["contradictions"]:
        return "F", ["intermediate result contradicts the verified answer: " +
                     "; ".join(c["equation"] for c in chk["contradictions"])]
    if a == "conflicting_final_answers":
        return "D", ["text states conflicting final answers: " + ", ".join(map(str, chk["answer_claims"]))]
    if source["license_status"] != "clear" or source["source_class"] == "unknown":
        return "D", ["source or licence unclear"]
    if a == "correct":
        if chk["step_status"] == "all_steps_checked":
            return "S", ["answer verified", "all key steps independently verified"]
        if professional_review:
            return "A", ["answer verified", "explanation professionally reviewed"]
        if chk["step_status"] == "no_reasoning_answer_only":
            return "B", ["answer verified", "no reasoning given; final-answer training only"]
        return "B", ["answer verified", "explanation not fully checkable; final-answer training only"]
    # answer not verified
    if agreement and agreement.get("agreeing_teachers", 0) >= 2:
        return "C", ["no independent verification", "teachers agree, which is not proof of correctness"]
    if a == "no_answer_found":
        return "D", ["no final answer could be identified"]
    return "D", ["insufficient evidence"]


def eligible_uses(grade):
    return {
        "highest_quality_pool": grade == "S",
        "full_text_training": grade in ("S", "A"),
        "final_answer_only_training": grade in ("S", "A", "B"),
        "quarantine": grade in ("C", "D"),
        "exclude_or_correction_sample": grade == "F",
    }


# ------------------------------------------------------------------ layer 2
def teacher_agreement(teacher_rows_by_id):
    """teacher_rows_by_id: sample_id -> list of (teacher_model, teacher_output, task, question)."""
    out = {}
    for sid, rows in teacher_rows_by_id.items():
        answers = {}
        for model, text, task, q in rows:
            fa = extract_final_answer(text or "", task)
            answers[model] = fa["answer"] if not fa["conflict"] else None
        vals = [v for v in answers.values() if v is not None]
        counts = Counter(vals)
        top, n = (counts.most_common(1)[0] if counts else (None, 0))
        task, q = rows[0][2], rows[0][3]
        rc = recompute(task, q)
        verified = normalize_answer(rc["answer"], task) if rc["status"] == "recomputed" else None
        out[sid] = {
            "teachers": answers,
            "teachers_with_answer": len(vals),
            "agreeing_teachers": n if len(vals) >= 2 else 0,
            "majority_answer": top,
            "all_agree": len(vals) >= 2 and n == len(vals) and len(vals) == len(rows),
            "majority_matches_verified": (top == verified) if (top is not None and verified is not None) else None,
        }
    return out


# ------------------------------------------------------------------ layer 6
def _norm_q(s):
    return " ".join((s or "").lower().split())


def template_of(s):
    s = _norm_q(s)
    s = re.sub(r"\d+", "N", s)
    s = re.sub(r"\b[a-z]+\b", lambda m: "W" if m.group(0) not in STOP_T else m.group(0), s)
    return s


STOP_T = set("""has gives more how many does now there are and each box holds in total is taller than who the
tallest shortest second what python code print here list write reverse order as comma separated on answer line
with no extra words compute minus left one bag a third two of this does""".split())


def _shingles(s, k=5):
    s = _norm_q(s)
    return {s[i:i + k] for i in range(max(1, len(s) - k + 1))}


def dedup_and_contamination(rows, text_key, eval_sets, near_threshold=0.8):
    """rows: list of dicts. eval_sets: name -> list of question strings."""
    res = [dict() for _ in rows]
    # exact duplicates of (question, completion)
    seen = {}
    for i, r in enumerate(rows):
        key = hashlib.sha256((_norm_q(r.get("input")) + "\u0000" + _norm_q(r.get(text_key))).encode()).hexdigest()
        if key in seen:
            res[i]["exact_duplicate_of"] = seen[key]
        else:
            seen[key] = i
            res[i]["exact_duplicate_of"] = None
    # same question repeated (e.g. two teachers) is not a duplicate of content; count separately
    qcount = Counter(_norm_q(r.get("input")) for r in rows)
    # train / eval overlap
    eval_norm = {name: {_norm_q(q) for q in qs} for name, qs in eval_sets.items()}
    eval_sh = {name: [(q, _shingles(q)) for q in {_norm_q(x) for x in qs}] for name, qs in eval_sets.items()}
    templates = Counter(template_of(r.get("input")) for r in rows)
    for i, r in enumerate(rows):
        q = _norm_q(r.get("input"))
        res[i]["same_question_rows"] = qcount[q]
        res[i]["eval_overlap_exact"] = [name for name, s in eval_norm.items() if q in s]
        near = []
        sh = _shingles(q)
        for name, lst in eval_sh.items():
            for eq, esh in lst:
                if eq == q:
                    continue
                j = len(sh & esh) / max(1, len(sh | esh))
                if j >= near_threshold:
                    near.append({"eval_set": name, "jaccard": round(j, 3)})
                    break
        res[i]["eval_overlap_near"] = near
        res[i]["template"] = template_of(r.get("input"))
        res[i]["template_count"] = templates[res[i]["template"]]
        ref = str(r.get("reference_answer") or "")
        task = r["task_category"]
        if task.startswith("logic"):
            # the answer is one of the names given in the question by construction: not leakage
            leak = False
            res[i]["answer_leakage_note"] = "not_applicable_answer_is_a_name_from_the_question"
        elif task.startswith("instruction"):
            leak = bool(ref) and _norm_q(ref) in q
        elif task.startswith("code"):
            # the program text is given; leakage only if the computed output is written in the question
            leak = False
            res[i]["answer_leakage_note"] = "not_applicable_code_output_is_computed_not_stated"
        else:
            leak = bool(ref) and ref in re.findall(r"-?\d+", q)
        res[i]["answer_leakage_in_question"] = leak
        res[i]["license_clear"] = classify_source(r)["license_status"] == "clear"
    # near duplicates within the dataset: compare questions of different rows with same template
    by_t = defaultdict(list)
    for i, r in enumerate(rows):
        by_t[res[i]["template"]].append(i)
    for i in range(len(rows)):
        res[i]["near_duplicate_of"] = None
    for t, idxs in by_t.items():
        if len(idxs) > 400:
            for i in idxs:
                res[i]["near_duplicate_check"] = "skipped_template_too_large"
            continue
        shs = {i: _shingles(rows[i].get("input")) for i in idxs}
        for a_pos, i in enumerate(idxs):
            for j in idxs[:a_pos]:
                if _norm_q(rows[i].get("input")) == _norm_q(rows[j].get("input")):
                    continue
                jac = len(shs[i] & shs[j]) / max(1, len(shs[i] | shs[j]))
                if jac >= 0.9:
                    res[i]["near_duplicate_of"] = j
                    break
    return res, templates


LAYER6_NOT_YET_CHECKABLE = {
    "semantic_near_duplicates": "not_yet_checkable: only character-shingle similarity is implemented; paraphrase detection needs an embedding model",
    "stale_knowledge": "not_yet_checkable: the current Genesis tasks are synthetic and timeless; needs dated sources for factual data",
    "near_overlap_with_eval_by_meaning": "not_yet_checkable: only exact and character-shingle overlap are checked",
}
