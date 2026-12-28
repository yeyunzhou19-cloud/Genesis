#!/usr/bin/env python3
"""Round-2 inputs: reuse stage-1 train/validation unchanged; build a larger held-out test set.

Test composition (target 1,000):
  - the 195 stage-1 test items, unchanged (subset "stage1_195")
  - more items from the same held-out families (add 700-999, mul 25-39, 4-person logic, loop code,
    shape-word reversal)
  - new held-out families never used in training: subtraction word problems, 3-number addition,
    5-person ordering, code with if/else, alphabetical sorting instruction.
All items are deduplicated against train, validation and each other on normalized input.
"""
import argparse, hashlib, json, os, random, sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "datasets"))
import build_tasks as bt  # noqa: E402

SYSTEM = bt.SYSTEM
NAMES, ITEMS = bt.NAMES, bt.ITEMS


def h(s):
    return hashlib.sha256(s.encode()).hexdigest()[:16]


def norm(s):
    return " ".join(s.lower().split())


def sub_word(rng):
    a, b = rng.randint(300, 999), rng.randint(10, 299)
    n1, n2, it = rng.choice(NAMES), rng.choice(NAMES), rng.choice(ITEMS)
    return f"{n1} has {a} {it}. {n1} gives {n2} {b} {it}. How many {it} does {n1} have left?", str(a - b)


def add3(rng):
    a, b, c = (rng.randint(100, 999) for _ in range(3))
    n1, it = rng.choice(NAMES), rng.choice(ITEMS)
    return f"{n1} has {a} {it} in one bag, {b} {it} in a second bag and {c} {it} in a third bag. How many {it} does {n1} have in total?", str(a + b + c)


def logic5(rng):
    order = rng.sample(NAMES, 5)
    facts = [f"{order[i]} is taller than {order[i+1]}." for i in range(4)]
    rng.shuffle(facts)
    tallest = rng.random() < 0.5
    return " ".join(facts) + (" Who is the tallest?" if tallest else " Who is the shortest?"), (order[0] if tallest else order[-1])


def code_if(rng):
    x, y = rng.randint(2, 40), rng.randint(2, 40)
    return (f"What does this Python code print?\n\nx = {x}\ny = {y}\nif x > y:\n    print(x - y)\nelse:\n    print(y - x)"), str(abs(x - y))


def sort_alpha(rng):
    pool = ["dog", "cat", "bird", "fish", "horse", "sheep", "goat", "duck"]
    ws = rng.sample(pool, rng.randint(3, 5))
    return (f"Here is a list: {', '.join(ws)}. Write the list in alphabetical order as a comma-separated list "
            f"on the answer line, with no extra words."), ", ".join(sorted(ws))


def code_loop_wide(rng):
    n, k = rng.randint(3, 12), rng.randint(2, 9)
    return f"What does this Python code print?\n\ns = 0\nfor i in range({n}):\n    s += i * {k}\nprint(s)", str(sum(i * k for i in range(n)))


def row(sid, task, q, ans, subset, diff="medium"):
    return {"sample_id": sid, "split": "test", "task_category": task, "difficulty": diff, "system": SYSTEM,
            "input": q, "reference_answer": ans, "teacher_output": None, "teacher_model": None,
            "teacher_revision": None, "verification_result": None,
            "source": "genesis_programmatic_task_generator_v2", "license": "CC0-1.0 (self-constructed)",
            "quality_score": None, "dedup_key": h(norm(q)), "test_subset": subset}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage1", required=True, help="stage-1 datasets dir")
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=20261229)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    load = lambda p: [json.loads(l) for l in open(p)]
    train, val, test1 = (load(os.path.join(a.stage1, f"{s}.inputs.jsonl")) for s in ["train", "validation", "test"])
    for name, rows in [("train", train), ("validation", val)]:
        with open(os.path.join(a.out, f"{name}.inputs.jsonl"), "w") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    seen = {norm(r["input"]) for r in train + val + test1}
    out = []
    for r in test1:
        r = dict(r); r["test_subset"] = "stage1_195"; out.append(r)

    def fill(task, gen, n, subset, prefix):
        rng = random.Random(a.seed + int(h(task + subset)[:6], 16))
        made, tries = 0, 0
        while made < n and tries < n * 200:
            tries += 1
            res = gen(rng)
            q, ans = res[0], res[1]
            if norm(q) in seen:
                continue
            seen.add(norm(q))
            out.append(row(f"test2-{prefix}-{made:04d}", task, q, ans, subset))
            made += 1
        return made

    plan = [
        ("math_word_add", lambda r: bt.math_add(r, "test"), 160, "same_family_more", "add"),
        ("math_word_mul", lambda r: bt.math_mul(r, "test"), 160, "same_family_more", "mul"),
        ("logic_ordering", lambda r: bt.logic_order(r, "test"), 160, "same_family_more", "logic4"),
        ("code_output", code_loop_wide, 125, "same_family_more", "loop"),
        ("instruction_format", lambda r: bt.instruction_format(r, "test"), 160, "same_family_more", "rev"),
        ("math_word_sub", sub_word, 40, "new_family", "sub"),
        ("math_word_add3", add3, 40, "new_family", "add3"),
        ("logic_ordering5", logic5, 40, "new_family", "logic5"),
        ("code_if_else", code_if, 40, "new_family", "ifelse"),
        ("instruction_sort", sort_alpha, 40, "new_family", "sort"),
    ]
    made = {}
    for task, gen, n, subset, prefix in plan:
        made[prefix] = fill(task, gen, n, subset, prefix)
    with open(os.path.join(a.out, "test.inputs.jsonl"), "w") as f:
        for r in out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    keys = {"train": {h(norm(r["input"])) for r in train}, "validation": {h(norm(r["input"])) for r in val},
            "test": {r["dedup_key"] for r in out}}
    overlap = {f"{x}&{y}": len(keys[x] & keys[y]) for x in keys for y in keys if x < y}
    # near-duplicate check: same input ignoring numbers (template + names) is expected across splits;
    # report exact duplicates only, plus duplicate ids.
    ids = [r["sample_id"] for r in out]
    summ = {"seed": a.seed, "counts": {"train": len(train), "validation": len(val), "test": len(out)},
            "test_unique_inputs": len(keys["test"]), "duplicate_sample_ids": len(ids) - len(set(ids)),
            "filled": made, "cross_split_exact_overlap": overlap,
            "test_by_subset": {s: sum(r["test_subset"] == s for r in out) for s in ["stage1_195", "same_family_more", "new_family"]},
            "test_by_task": {t: sum(r["task_category"] == t for r in out) for t in sorted({r["task_category"] for r in out})}}
    json.dump(summ, open(os.path.join(a.out, "build_summary.json"), "w"), indent=1)
    print(json.dumps(summ))


if __name__ == "__main__":
    main()
