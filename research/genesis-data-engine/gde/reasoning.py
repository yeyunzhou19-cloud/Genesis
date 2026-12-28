"""Layer 4 support: find reasoning text that the engine could NOT check.

Conservative rule: an explanation is 'fully checked' only if, after removing the final-answer
statements and the steps the engine verified, nothing but recognised framing remains.
Recognised framing is limited to:
  - sentences copied from the question,
  - short lead-ins that state no fact ('To find the total ...', 'Here is the step-by-step ...'),
  - a clause that only announces the result of a verified equation on the same line
    ('Eli now has 131 + 95 = 226 cards.', 'So, there are 128 shells in total.').
Anything else (for example the Chinese '因为25加了三次', 'because 25 was added three times') is unchecked.
"""
import re

from .steps import extract_equations, normalize_math_text

LEADIN = re.compile(
    r"^(?:"
    r"to (?:find|determine|calculate|compute)\b[^=]*"
    r"|here'?s the step-by-step (?:reasoning|calculation)"
    r"|let'?s [^=]*"
    r"|step \d+"
    r"|explanation"
    r"|solution"
    r")$",
    re.I,
)

# a clause that announces a result; allowed only if the same line carries a verified equation
ANNOUNCER = re.compile(
    r"^(?:so,? |therefore,? |thus,? )?(?:"
    r"[a-z]+(?: [a-z]+)? (?:now )?has"
    r"|there are|there is"
    r"|the total(?: number)?(?: of [a-z]+)?(?: is)?"
    r"|the answer is|the result is"
    r"|[a-z ]*in total"
    r")[a-z ]*$",
    re.I,
)


def _norm_sentence(s):
    return " ".join(re.sub(r"[^\w\s]", " ", s.lower()).split())


def _question_sentences(question):
    q = question or ""
    parts = re.split(r"(?<=[.!?。])\s+|\n+", q)
    out = {_norm_sentence(p) for p in parts if p.strip()}
    out.add(_norm_sentence(q))
    return out


def _remove_equation_spans(line):
    """Remove verified/checked equation text from a normalized line. Returns (line, had_equation, all_correct)."""
    eqs = extract_equations(line)
    if not eqs:
        return line, False, True
    for e in eqs:
        pat = r"\s*".join(re.escape(t) for t in e["equation"].split())
        line = re.sub(pat, " = ", line, count=1)
    return line, True, all(e["correct"] for e in eqs)


def unchecked_segments(text, question, task):
    t = normalize_math_text(text)
    # final answer statements are checked by layer 3, not reasoning
    t = re.sub(r"Answer\s*[:：][^\n]*", " ", t, flags=re.I)
    t = re.sub(r"(?:最终)?答案\s*(?:是|为|[:：])?\s*-?\d+", " ", t)
    t = re.sub(r"\\boxed\s*\{[^{}]*\}", " ", t)
    t = t.replace("\\(", " ").replace("\\)", " ").replace("```", " ")
    qs = _question_sentences(question)
    unchecked = []
    for raw in t.splitlines():
        line, had_eq, eq_ok = _remove_equation_spans(raw)
        # program-generated code explanation: 'x = 6, y = 23, so x - y = 6 - 23 = -17'
        m = re.fullmatch(r"\s*x\s*=\s*(-?\d+)\s*,\s*y\s*=\s*(-?\d+)\s*,\s*so\s*x\s*([-+*])\s*y\s*(?:=\s*)*", line)
        if m and had_eq and task.startswith("code"):
            qx, qy = re.findall(r"[xy]\s*=\s*(-?\d+)", question or "")[:2] or (None, None)
            if (m.group(1), m.group(2)) != (qx, qy):
                unchecked.append(raw.strip() + " [assignment differs from the program]")
            continue
        # checked non-arithmetic claims
        line = re.sub(r"\b[A-Z][a-z]+ is (?:taller|shorter) than [A-Z][a-z]+\.?", " ", line)
        line = re.sub(r"From tallest to shortest\s*:", " ", line)
        line = re.sub(r"\b[A-Z][a-z]+(?:\s*>\s*[A-Z][a-z]+)+\.?", " ", line)
        line = re.sub(r"\b[Tt]he (?:tallest|shortest)(?: person)? is [A-Z][a-z]+\.?", " ", line)
        line = re.sub(r"The list is [^.]*\.", " ", line)
        line = re.sub(r"Reversed,? it is [^.\n]*\.?", " ", line)
        line = line.replace("=", " ")
        for seg in re.split(r"(?<=[.!?。！？])\s+|[;；\n]|\s{2,}", line):
            s = seg.strip(" \t-*•")
            if not s or not re.search(r"[^\W\d_]", s):
                continue
            if _norm_sentence(s) in qs:
                continue
            if LEADIN.match(s.strip(" .")):
                continue
            words_only = re.sub(r"-?\d+", " ", s)
            if had_eq and eq_ok and ANNOUNCER.match(" ".join(words_only.replace(".", " ").split())):
                continue
            if task == "instruction_format" and re.fullmatch(r"[a-z]+(?:\s*,\s*[a-z]+)+\.?", s.strip(), re.I):
                continue  # bare list = the answer itself
            if task.startswith("logic") and re.fullmatch(r"[A-Z][a-z]+(?: is the (?:tallest|shortest))?\.?", s.strip()):
                continue  # bare answer
            unchecked.append(s)
    return unchecked
