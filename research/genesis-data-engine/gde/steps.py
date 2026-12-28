"""Step-by-step reasoning checks (layer 4).

1. Every arithmetic equation written in the answer is recomputed (supports + - * /, chains
   such as 'x - y = 6 - 23 = -17', unicode/LaTeX operators, unit words such as 'boxes' or
   'stickers/box', Chinese text and full-width symbols).
2. Claims such as 'X is taller than Y', ordering chains 'A > B > C', 'the tallest is X' and
   'reversed, it is ...' are checked against the question.
3. Intermediate results are compared with the independently verified result.
4. Reasoning text that cannot be checked is reported as unchecked, so it cannot count as
   'key steps independently verified'.
"""
import re
from fractions import Fraction

from .solvers import NAME, _chain_from_taller

OPS = {"+": "+", "-": "-", "\u2212": "-", "\u2013": "-", "*": "*", "\u00d7": "*", "\u22c5": "*", "\u00b7": "*",
       "/": "/", "\u00f7": "/"}


def normalize_math_text(t):
    t = t or ""
    t = t.replace("\\times", " \u00d7 ").replace("\\cdot", " \u00d7 ").replace("\\div", " \u00f7 ")
    t = re.sub(r"\\text\s*\{([^{}]*)\}", r" \1 ", t)
    t = t.replace("\\,", " ").replace("\\!", " ").replace("\\left", " ").replace("\\right", " ")
    t = t.translate(str.maketrans("\uff10\uff11\uff12\uff13\uff14\uff15\uff16\uff17\uff18\uff19\uff0b\uff0d\uff0a\uff0f\uff1d\uff08\uff09", "0123456789+-*/=()"))
    t = t.replace("\\(", " ").replace("\\)", " ").replace("\\[", " ").replace("\\]", " ").replace("$", " ")
    # letter x used as a multiplication sign between numbers / unit words: '14 x 10', '12 boxes x 19'
    t = re.sub(r"(?<=\d)\s*[xX]\s*(?=\d)", " * ", t)
    t = re.sub(r"(?<=[A-Za-z])\s+[xX]\s+(?=\d)", " * ", t)
    t = re.sub(r"(?<=[A-Za-z])/(?=[A-Za-z])", " per ", t)
    t = t.replace(chr(96), " ")
    # verbal equality: '14 + 26, which equals 30' / 'is equal to'
    t = re.sub(r",?\s*(?:which\s+)?(?:equals|is equal to|equal to)\s*", " = ", t, flags=re.I)
    t = re.sub(r",?\s*(?:resulting in|results in)\s*", " = ", t, flags=re.I)
    return t


TOKEN = re.compile(r"\d+(?:\.\d+)?|[-\u2212\u2013+*\u00d7\u22c5\u00b7/\u00f7=()]|[^\W\d_]+", re.UNICODE)


def _is_num(tok):
    return re.fullmatch(r"\d+(?:\.\d+)?", tok) is not None


def _eval_expr(toks):
    """Evaluate flat arithmetic tokens with * / before + -. Returns Fraction or None."""
    toks = list(toks)
    while toks and toks[0] == "(" and toks.count("(") > toks.count(")"):
        toks = toks[1:]
    while toks and toks[-1] == ")" and toks.count(")") > toks.count("("):
        toks = toks[:-1]
    if not toks:
        return None
    while "(" in toks:
        i = max(i for i, t in enumerate(toks) if t == "(")
        if ")" not in toks[i:]:
            return None
        j = toks.index(")", i)
        v = _eval_expr(toks[i + 1:j])
        if v is None:
            return None
        toks = toks[:i] + [("n", v)] + toks[j + 1:]
    vals, ops, expect_val, sign = [], [], True, 1
    for t in toks:
        if expect_val:
            if isinstance(t, str) and t in ("-", "\u2212", "\u2013") and sign == 1:
                sign = -1
                continue
            if isinstance(t, tuple):
                vals.append(sign * t[1]); sign = 1; expect_val = False; continue
            if _is_num(t):
                vals.append(sign * Fraction(t)); sign = 1; expect_val = False; continue
            return None
        if isinstance(t, str) and t in OPS:
            ops.append(OPS[t]); expect_val = True; continue
        return None
    if expect_val or len(vals) != len(ops) + 1:
        return None
    v2, o2 = [vals[0]], []
    for op, v in zip(ops, vals[1:]):
        if op == "*":
            v2[-1] = v2[-1] * v
        elif op == "/":
            if v == 0:
                return None
            v2[-1] = v2[-1] / v
        else:
            v2.append(v); o2.append(op)
    res = v2[0]
    for op, v in zip(o2, v2[1:]):
        res = res + v if op == "+" else res - v
    return res


def fmt(fr):
    if fr is None:
        return None
    return str(fr.numerator) if fr.denominator == 1 else str(float(fr))


def extract_equations(text):
    eqs = []
    t = normalize_math_text(text)
    for line in t.splitlines():
        if "=" not in line:
            continue
        toks = TOKEN.findall(line)
        n = len(toks)
        i = 0
        while i < n:
            if not _is_num(toks[i]):
                i += 1
                continue
            start = i - 1 if i > 0 and toks[i - 1] == "(" else i
            parts, cur, depth, k, saw_eq = [], [], 0, start, False
            while k < n:
                tk = toks[k]
                if tk == "(":
                    depth += 1; cur.append(tk)
                elif tk == ")":
                    if depth == 0:
                        break
                    depth -= 1; cur.append(tk)
                elif tk == "=":
                    parts.append(cur); cur = []; saw_eq = True
                elif _is_num(tk) or tk in OPS:
                    cur.append(tk)
                elif tk.isalpha():
                    # unit words (possibly several: 'stickers per box') are skipped only when they
                    # follow a number and are followed by an operator, '=', ')' or the end
                    prv = cur[-1] if cur else None
                    unit_ok = prv is not None and (_is_num(prv) or prv == ")")
                    j = k
                    while j < n and toks[j].isalpha():
                        j += 1
                    nxt = toks[j] if j < n else None
                    if unit_ok and (nxt is None or nxt in OPS or nxt in ("=", ")")):
                        k = j
                        continue
                    break
                else:
                    break
                k += 1
            if saw_eq:
                parts.append(cur)
                vals = [_eval_expr(p) for p in parts]
                if len(vals) >= 2 and all(v is not None for v in vals):
                    eqs.append({"equation": " ".join(toks[start:k]), "values": [fmt(v) for v in vals],
                                "correct": all(v == vals[0] for v in vals),
                                "has_operation": any(any(isinstance(x, str) and x in OPS for x in p) for p in parts),
                                "operands": [x for p in parts for x in p if isinstance(x, str) and _is_num(x)],
                                "result": fmt(vals[-1])})
                i = max(k, i + 1)
            else:
                i += 1
    return [e for e in eqs if e["has_operation"]]


def check_logic_claims(text, question, task):
    checks = []
    if not task.startswith("logic"):
        return checks
    chain = _chain_from_taller(question)
    if chain is None:
        return checks
    pos = {nm: i for i, nm in enumerate(chain)}
    body = re.sub(r"Answer\s*:.*", "", text or "")
    for a, b in re.findall(r"(%s) is taller than (%s)" % (NAME, NAME), body):
        if a in pos and b in pos:
            checks.append({"claim": f"{a} is taller than {b}", "correct": pos[a] < pos[b]})
    for a, b in re.findall(r"(%s) is shorter than (%s)" % (NAME, NAME), body):
        if a in pos and b in pos:
            checks.append({"claim": f"{a} is shorter than {b}", "correct": pos[a] > pos[b]})
    for m in re.finditer(r"(%s(?:\s*>\s*%s)+)" % (NAME, NAME), body):
        seq = [s.strip() for s in m.group(1).split(">")]
        ok = all(s in pos for s in seq) and all(pos[x] < pos[y] for x, y in zip(seq, seq[1:]))
        checks.append({"claim": m.group(1), "correct": ok})
    for m in re.finditer(r"[Tt]he (tallest|shortest)(?: person)? is (%s)" % NAME, body):
        want = chain[0] if m.group(1) == "tallest" else chain[-1]
        checks.append({"claim": m.group(0), "correct": m.group(2) == want})
    return checks


def check_list_claims(text, question, task):
    checks = []
    if task != "instruction_format":
        return checks
    m = re.search(r"(?:Here is|is) a list:\s*(.*?)\.\s*Write", question)
    if not m:
        return checks
    items = [x.strip().lower() for x in m.group(1).split(",")]
    body = re.sub(r"Answer\s*:.*", "", text or "")
    m2 = re.search(r"The list is ([^.]+)\.", body)
    if m2:
        got = [x.strip().lower() for x in m2.group(1).split(",")]
        checks.append({"claim": m2.group(0), "correct": got == items})
    m3 = re.search(r"Reversed,? it is ([^.\n]+)", body)
    if m3:
        got = [x.strip().lower() for x in m3.group(1).split(",")]
        checks.append({"claim": m3.group(0).strip(), "correct": got == list(reversed(items))})
    return checks
