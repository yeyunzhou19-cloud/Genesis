"""Round-2 verifier: stage-1 verify.py rules, extended to the new held-out task families.

For the five stage-1 task names the result is identical to evaluation/verify.py.
"""
import os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "evaluation"))
from verify import extract_answer, normalize as _norm1, verify as _verify1  # noqa: E402

STAGE1 = {"math_word_add", "math_word_mul", "logic_ordering", "code_output", "instruction_format"}


def verify(output_text, reference, task):
    if task in STAGE1:
        return _verify1(output_text, reference, task)
    got = extract_answer(output_text)
    if task in ("math_word_sub", "math_word_add3", "code_if_else"):
        g = _norm1(got, "code_output")
        ref = _norm1(reference, "code_output")
    elif task == "logic_ordering5":
        g = _norm1(got, "logic_ordering")
        ref = _norm1(reference, "logic_ordering")
    elif task == "instruction_sort":
        g = _norm1(got, "instruction_format")
        ref = _norm1(reference, "instruction_format")
    else:
        raise ValueError(task)
    return {"extracted": g, "reference": ref, "correct": g is not None and g == ref,
            "has_answer_line": got is not None}


def content_answer(text):
    """Final answer stated by a teacher, whether or not it used the 'Answer:' label.

    Uses the text after the last 'Answer:' if present; otherwise the last non-empty line.
    """
    a = extract_answer(text)
    if a is not None:
        return a, True
    lines = [l for l in text.strip().splitlines() if l.strip()]
    return (lines[-1].strip() if lines else None), False


def verify_content(output_text, reference, task):
    """Independent program check of a teacher's final answer against the reference answer."""
    ans, labelled = content_answer(output_text)
    proxy = "math" if task in ("math_word_sub", "math_word_add3", "code_if_else") else (
        "logic_ordering" if task == "logic_ordering5" else ("instruction_format" if task == "instruction_sort" else task))
    g = _norm1(ans, proxy) if ans is not None else None
    ref = _norm1(reference, proxy)
    return {"extracted": g, "reference": ref, "correct": g is not None and g == ref, "labelled": labelled}
