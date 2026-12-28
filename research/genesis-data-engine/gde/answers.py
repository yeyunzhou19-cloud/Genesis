"""Final-answer extraction for the data engine (layer 3).

The historical checkers take the LAST integer (evaluation/verify.py normalize) or fall back to
the last non-empty line (round4/evaluation/verify2.py verify_content). This extractor instead:
- collects every place where the text explicitly states a final answer ('Answer:' labels,
  'final answer is', Chinese final-answer phrase, boxed answers, a bare number on its own line
  right after a line ending with ':' or a code fence);
- for numeric tasks, accepts a span when it states ONE number and no arithmetic operator
  (or the right-hand side of an equation); otherwise the answer is 'unparsed';
- reports a conflict when the text states two different final answers.
It never picks 'the last number somewhere in the text'.
"""
import re

from .solvers import normalize_answer
from .steps import normalize_math_text

FENCE = re.compile(r"`{3}\w*")
BOXED = re.compile(r"\\boxed\{([^{}]*)\}")
ZH_FINAL = re.compile(r"最终答案\s*(?:是|为|:|：)?\s*\**\s*(-?\d+)")
EN_FINAL = re.compile(r"final answer\s*(?:is|:)?\s*\**\s*(-?\d+)", re.I)
LATER_OUTPUT = re.compile(r"(?:prints|printed|output is|result is)\s*[:：]?\s*[\"'`]?\s*(-?\d+)", re.I)
LABEL = re.compile(r"Answer\s*[:：][ \t]*([^\n]*)", re.I)


def numeric_task(task):
    return task.startswith("math") or task.startswith("code")


def numeric_claim(span):
    """The single numeric value stated by a short span, else None."""
    s = normalize_math_text(span).replace("**", " ").strip()
    m = BOXED.search(s)
    if m:
        s = m.group(1)
    if "=" in s:
        s = s.rsplit("=", 1)[1]
    s = s.strip()
    nums = re.findall(r"-?\d[\d,]*", s)
    if len(nums) != 1:
        return None
    rest = re.sub(r"-?\d[\d,]*", " ", s)
    if re.search(r"[+*/×÷=]", rest) or re.search(r"\d\s*-\s*\d", s):
        return None
    return nums[0].replace(",", "")


def logic_claim(span):
    """Reduce a logic answer span to the person it states, when clear."""
    s = (span or "").strip()
    names = re.findall(r"\b[A-Z][a-z]+\b", s)
    if len(set(names)) <= 1:
        return s
    m = re.search(r"(?:tallest|shortest)(?: person)? is ([A-Z][a-z]+)", s)
    if m:
        return m.group(1)
    return s


def _lines(text):
    out = []
    infence = False
    for l in (text or "").splitlines():
        s = l.strip()
        if FENCE.fullmatch(s):
            infence = not infence
            continue
        if not s or s in ("\\[", "\\]", "$$"):
            continue
        if infence and re.search(r"[=()]|\bprint\b", s):
            continue  # a quoted copy of the program, not an output
        out.append(s)
    return out


def _standalone_outputs(text):
    """Bare numbers on their own line right after a line ending in ':' or a code fence."""
    found = []
    raw = (text or "").splitlines()
    for idx, l in enumerate(raw):
        s = l.strip()
        if re.fullmatch(r"-?\d+", s):
            prev = next((raw[j].strip() for j in range(idx - 1, -1, -1) if raw[j].strip()), "")
            if prev.endswith(":") or prev.endswith("：") or FENCE.fullmatch(prev):
                found.append(s)
    return found


def extract_final_answer(text, task):
    text = text or ""
    claims = []  # (method, value or None)
    labels = [m.group(1).strip() for m in LABEL.finditer(text)]
    labels = [l for l in labels if l]
    for l in labels:
        if numeric_task(task):
            v = numeric_claim(l)
        elif task.startswith("logic"):
            v = logic_claim(l)
        else:
            v = l
        claims.append(("answer_label", v))
    for rx in (ZH_FINAL, EN_FINAL):
        for m in rx.finditer(text):
            claims.append(("final_answer_phrase", m.group(1)))
    if not labels:
        for b in BOXED.findall(text):
            v = numeric_claim(b) if numeric_task(task) else b
            claims.append(("boxed", v))
    if numeric_task(task):
        for v in _standalone_outputs(text):
            claims.append(("stated_output_line", v))
    if numeric_task(task) and any(m == "stated_output_line" for m, _ in claims):
        # later statements of the printed result, e.g. 'So, the code prints "40".'
        for m in LATER_OUTPUT.finditer(text):
            claims.append(("later_output_statement", m.group(1)))
    method = claims[0][0] if claims else None
    if not claims:
        lines = _lines(text)
        if not lines:
            return {"answer": None, "method": "empty", "claims": [], "conflict": False, "unparsed": True}
        last = lines[-1]
        if numeric_task(task):
            v = numeric_claim(last)
            if v is None:
                # several sentences on one line: use the concluding sentence if it states one number
                sents = [x for x in re.split(r"(?<=[.!。])\s+", last) if x.strip()]
                if len(sents) > 1:
                    v = numeric_claim(sents[-1])
            if v is None:
                # concluding clause: '... which is 22.' / '... which is `7`.'
                m = re.search(r"which (?:is|equals|gives)\s*[`*]*\s*(-?\d+)[`*]*\s*[.!]?\s*$", last)
                if m:
                    v = m.group(1)
        elif task.startswith("logic"):
            v = logic_claim(last)
        else:
            v = last
        method = "last_line"
        if v is None:
            return {"answer": None, "method": "unparsed_last_line", "claims": [], "conflict": False,
                    "unparsed": True, "last_line": last}
        claims.append((method, v))
    norm = [normalize_answer(v, task) for _, v in claims if v is not None]
    distinct = []
    for x in norm:
        if x not in distinct:
            distinct.append(x)
    # explicit labels win as the stated answer when present; otherwise the last explicit statement
    label_norm = [normalize_answer(v, task) for mth, v in claims if mth == "answer_label" and v is not None]
    answer = label_norm[-1] if label_norm else (norm[0] if norm else None)
    return {"answer": answer, "method": method, "claims": distinct, "conflict": len(distinct) > 1,
            "unparsed": not norm}
