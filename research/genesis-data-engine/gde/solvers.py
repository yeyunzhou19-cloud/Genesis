"""Genesis Data Engine v0.1 - independent reference recomputation (layer 3).

Each solver reads ONLY the question text and recomputes the answer with a program.
It never reads the stored reference_answer; the stored reference is compared afterwards.
Domains without a solver return status "not_implemented" (never "passed").
"""
import ast
import re

NAME = r"[A-Z][a-z]+"


def solve_add(q):
    m = re.fullmatch(r"\s*Compute\s+(\d+)\s*\+\s*(\d+)\s*\.?\s*", q)
    if m:
        return str(int(m.group(1)) + int(m.group(2)))
    m = re.fullmatch(r"\s*(\w+) has (\d+) (\w+)\. (\w+) gives (\w+) (\d+) more \3\. How many \3 does \1 have now\?\s*", q)
    if m and m.group(1) == m.group(5):
        return str(int(m.group(2)) + int(m.group(6)))
    return None


def solve_mul(q):
    m = re.fullmatch(r"\s*There are (\d+) boxes and each box holds (\d+) (\w+)\. How many \3 are there in total\?\s*", q)
    if m:
        return str(int(m.group(1)) * int(m.group(2)))
    return None


def solve_sub(q):
    m = re.fullmatch(r"\s*What is (\d+) minus (\d+)\?\s*", q)
    if m:
        return str(int(m.group(1)) - int(m.group(2)))
    m = re.fullmatch(r"\s*(\w+) has (\d+) (\w+)\. \1 gives (\w+) (\d+) \3\. How many \3 does \1 have left\?\s*", q)
    if m:
        return str(int(m.group(2)) - int(m.group(5)))
    return None


def solve_add3(q):
    m = re.fullmatch(r"\s*(\w+) has (\d+) (\w+) in one bag, (\d+) \3 in a second bag and (\d+) \3 in a third bag\. How many \3 does \1 have in total\?\s*", q)
    if m:
        return str(int(m.group(2)) + int(m.group(4)) + int(m.group(5)))
    return None


def _chain_from_taller(q):
    facts = re.findall(r"(%s) is taller than (%s)\." % (NAME, NAME), q)
    if not facts:
        return None
    taller, shorter_of = {}, set()
    for a, b in facts:
        if a in taller:
            return None
        taller[a] = b
        shorter_of.add(b)
    tops = [a for a, _ in facts if a not in shorter_of]
    if len(set(tops)) != 1:
        return None
    chain = [tops[0]]
    while chain[-1] in taller:
        chain.append(taller[chain[-1]])
        if len(chain) > len(facts) + 1:
            return None
    people = {p for f in facts for p in f}
    if len(chain) != len(people) or len(facts) != len(people) - 1:
        return None
    return chain  # tallest -> shortest


def solve_logic(q):
    m = re.search(r"People and heights:\s*(.*?)\.\s*Who is the (\w+(?: \w+)?)\?", q)
    if m:
        pairs = re.findall(r"(%s) is (\d+) cm" % NAME, m.group(1))
        if len(pairs) < 2 or len({h for _, h in pairs}) != len(pairs):
            return None
        order = [n for n, _ in sorted(pairs, key=lambda p: -int(p[1]))]
        idx = {"tallest": 0, "second tallest": 1, "shortest": len(order) - 1}.get(m.group(2))
        return None if idx is None else order[idx]
    chain = _chain_from_taller(q)
    if chain is None:
        return None
    if "Who is the second tallest?" in q:
        return chain[1] if len(chain) > 1 else None
    if "Who is the tallest?" in q:
        return chain[0]
    if "Who is the shortest?" in q:
        return chain[-1]
    return None


class _Unsupported(Exception):
    pass


def _ev(node, env):
    if isinstance(node, ast.Constant) and isinstance(node.value, int) and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.Name):
        if node.id not in env:
            raise _Unsupported(node.id)
        return env[node.id]
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult)):
        a, b = _ev(node.left, env), _ev(node.right, env)
        return a + b if isinstance(node.op, ast.Add) else a - b if isinstance(node.op, ast.Sub) else a * b
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_ev(node.operand, env)
    if isinstance(node, ast.Compare) and len(node.ops) == 1:
        a, b = _ev(node.left, env), _ev(node.comparators[0], env)
        for k, v in ((ast.Gt, a > b), (ast.Lt, a < b), (ast.GtE, a >= b), (ast.LtE, a <= b),
                     (ast.Eq, a == b), (ast.NotEq, a != b)):
            if isinstance(node.ops[0], k):
                return v
    raise _Unsupported(type(node).__name__)


def _run(stmts, env, out, budget):
    for st in stmts:
        budget[0] -= 1
        if budget[0] < 0:
            raise _Unsupported("budget")
        if isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name):
            env[st.targets[0].id] = _ev(st.value, env)
        elif isinstance(st, ast.AugAssign) and isinstance(st.target, ast.Name) and isinstance(st.op, (ast.Add, ast.Sub, ast.Mult)):
            cur, val = env[st.target.id], _ev(st.value, env)
            env[st.target.id] = cur + val if isinstance(st.op, ast.Add) else cur - val if isinstance(st.op, ast.Sub) else cur * val
        elif (isinstance(st, ast.Expr) and isinstance(st.value, ast.Call) and isinstance(st.value.func, ast.Name)
              and st.value.func.id == "print" and len(st.value.args) == 1 and not st.value.keywords):
            out.append(str(_ev(st.value.args[0], env)))
        elif (isinstance(st, ast.For) and isinstance(st.target, ast.Name) and isinstance(st.iter, ast.Call)
              and isinstance(st.iter.func, ast.Name) and st.iter.func.id == "range" and not st.orelse and not st.iter.keywords):
            for i in range(*[_ev(a, env) for a in st.iter.args]):
                env[st.target.id] = i
                _run(st.body, env, out, budget)
        elif isinstance(st, ast.If):
            _run(st.body if _ev(st.test, env) else st.orelse, env, out, budget)
        else:
            raise _Unsupported(type(st).__name__)


def solve_code(q):
    m = re.search(r"```(?:python)?\n?(.*?)```", q, re.S)
    src = m.group(1) if m else (q.split("\n", 1)[1] if "\n" in q else None)
    if not src or "print" not in src:
        return None
    try:
        tree = ast.parse(src.strip("\n"))
        out = []
        _run(tree.body, {}, out, [10000])
    except Exception:
        return None
    return "\n".join(out) if out else None


def solve_reverse(q):
    m = re.search(r"(?:Here is|is) a list:\s*(.*?)\.\s*Write (?:the list |it )?in reverse order", q)
    if not m:
        return None
    items = [x.strip() for x in m.group(1).split(",") if x.strip()]
    return ", ".join(reversed(items)) if items else None


def solve_sort(q):
    m = re.search(r"Here is a list:\s*(.*?)\.\s*Write the list in alphabetical order", q)
    if not m:
        return None
    items = [x.strip() for x in m.group(1).split(",") if x.strip()]
    return ", ".join(sorted(items)) if items else None


SOLVERS = {
    "math_word_add": solve_add,
    "math_word_mul": solve_mul,
    "math_word_sub": solve_sub,
    "math_word_add3": solve_add3,
    "logic_ordering": solve_logic,
    "logic_ordering5": solve_logic,
    "code_output": solve_code,
    "code_if_else": solve_code,
    "instruction_format": solve_reverse,
    "instruction_sort": solve_sort,
}

# Layer 3 coverage. Hooks marked not_implemented are placeholders and never report "passed".
DOMAIN_COVERAGE = {
    "math (Genesis templates)": "implemented: independent recomputation from the question text",
    "code output prediction (Genesis templates)": "implemented: restricted AST interpreter, no exec",
    "logic ordering (Genesis templates)": "implemented: chain / height ordering solver",
    "instruction list reverse/sort (Genesis templates)": "implemented",
    "programming with unit tests": "not_implemented: hook only (compile, run, unit tests in a sandbox)",
    "general logic / constraint solving": "not_implemented: hook only",
    "SQL": "not_implemented: hook only (execute in an isolated database)",
    "tool calls": "not_implemented: hook only (controlled environment)",
    "JSON schema": "not_implemented: hook only",
    "fact knowledge": "not_implemented: hook only (authoritative source cross-check)",
    "task planning": "not_implemented: hook only (simulated execution and acceptance)",
}


def recompute(task, question):
    fn = SOLVERS.get(task)
    if fn is None:
        return {"status": "not_implemented", "answer": None}
    try:
        ans = fn(question or "")
    except Exception:
        ans = None
    if ans is None:
        return {"status": "unparsed", "answer": None}
    return {"status": "recomputed", "answer": ans}


def normalize_answer(ans, task):
    """Normalize an answer for comparison. Never falls back to 'the last number in the text'."""
    if ans is None:
        return None
    a = str(ans).strip().strip("*").strip().strip("`").strip().rstrip(".").strip()
    if task.startswith("math") or task.startswith("code"):
        a = a.replace(",", "")
        if re.fullmatch(r"-?\d+", a):
            return a
        m = re.fullmatch(r"(-?\d+)\s+[A-Za-z]+", a)
        if m:
            return m.group(1)
        return a.lower()
    if task.startswith("instruction"):
        return ", ".join(p.strip().lower() for p in a.split(",") if p.strip())
    if task.startswith("logic"):
        names = re.findall(r"\b[A-Z][a-z]+\b", a)
        if len(set(names)) == 1:
            return names[0].lower()
        return a.lower()
    return a.lower()
