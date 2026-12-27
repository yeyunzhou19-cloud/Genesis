#!/usr/bin/env python3
"""Build the Genesis distillation task set (stage-1 scale) with programmatic ground truth.

Tasks are generated from fixed seeds, split by construction into train / validation / test
with disjoint numeric ranges or disjoint template families, so test items cannot appear in
training. Teacher outputs are added later by run_teacher.py; this file only writes inputs
and reference answers.

Usage: python build_tasks.py --out <dir>
"""
import argparse, hashlib, json, os, random

SYSTEM = "You are a careful assistant. Solve the problem and finish with a final line of the form Answer: followed by only the answer"

NAMES = ["Mia", "Leo", "Ava", "Noah", "Zoe", "Eli", "Ivy", "Max", "Ana", "Sam", "Lily", "Omar"]
ITEMS = ["apples", "books", "pencils", "marbles", "stickers", "coins", "shells", "cards"]


def h(s):
    return hashlib.sha256(s.encode()).hexdigest()[:16]


def math_add(rng, split):
    # disjoint operand ranges per split
    lo, hi = {"train": (10, 499), "validation": (500, 699), "test": (700, 999)}[split]
    a, b = rng.randint(lo, hi), rng.randint(lo, hi)
    n1, n2, it = rng.choice(NAMES), rng.choice(NAMES), rng.choice(ITEMS)
    q = f"{n1} has {a} {it}. {n2} gives {n1} {b} more {it}. How many {it} does {n1} have now?"
    return q, str(a + b), "easy" if a + b < 1000 else "medium"


def math_mul(rng, split):
    ra, rb = {"train": ((3, 19), (3, 19)), "validation": ((20, 24), (3, 19)), "test": ((25, 39), (4, 29))}[split]
    a, b = rng.randint(*ra), rng.randint(*rb)
    it = rng.choice(ITEMS)
    q = f"There are {a} boxes and each box holds {b} {it}. How many {it} are there in total?"
    return q, str(a * b), "medium"


def logic_order(rng, split):
    # train/validation use 3 entities, test uses 4 entities (unseen structure)
    k = 4 if split == "test" else 3
    names = rng.sample(NAMES, k)
    order = names[:]  # tallest -> shortest
    facts = [f"{order[i]} is taller than {order[i+1]}." for i in range(k - 1)]
    rng.shuffle(facts)
    ask_tallest = rng.random() < 0.5
    if split == "validation":
        # validation uses the same size but asks about the second position
        q = " ".join(facts) + f" Who is the second tallest?"
        return q, order[1], "medium"
    q = " ".join(facts) + (" Who is the tallest?" if ask_tallest else " Who is the shortest?")
    return q, (order[0] if ask_tallest else order[-1]), "easy" if k == 3 else "medium"


def code_output(rng, split):
    if split == "test":
        # unseen template: loop accumulation
        n = rng.randint(3, 9)
        k = rng.randint(2, 6)
        q = f"What does this Python code print?\n\ns = 0\nfor i in range({n}):\n    s += i * {k}\nprint(s)"
        return q, str(sum(i * k for i in range(n))), "medium"
    a, b = rng.randint(2, 30), rng.randint(2, 30)
    if split == "validation":
        q = f"What does this Python code print?\n\nx = {a}\ny = {b}\nprint(x * y - x)"
        return q, str(a * b - a), "easy"
    op = rng.choice(["+", "-", "*"])
    q = f"What does this Python code print?\n\nx = {a}\ny = {b}\nprint(x {op} y)"
    return q, str(eval(f"{a}{op}{b}")), "easy"


def instruction_format(rng, split):
    # instruction following: answer must be exactly N comma-separated items, reversed order
    words_train = ["red", "blue", "green", "black", "white", "pink", "brown", "gray"]
    words_test = ["circle", "square", "triangle", "cube", "sphere", "cone"]
    pool = words_test if split == "test" else words_train
    k = rng.randint(3, 5)
    ws = rng.sample(pool, k)
    q = (f"Here is a list: {', '.join(ws)}. Write the list in reverse order as a comma-separated list "
         f"on the answer line, with no extra words.")
    return q, ", ".join(reversed(ws)), "easy"


TASKS = {
    "math_word_add": math_add,
    "math_word_mul": math_mul,
    "logic_ordering": logic_order,
    "code_output": code_output,
    "instruction_format": instruction_format,
}


def norm(s):
    return " ".join(s.lower().split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=20261228)
    ap.add_argument("--train-per-task", type=int, default=200)
    ap.add_argument("--val-per-task", type=int, default=30)
    ap.add_argument("--test-per-task", type=int, default=40)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    seen = {}
    counts = {}
    for split, n in [("train", a.train_per_task), ("validation", a.val_per_task), ("test", a.test_per_task)]:
        rows = []
        for ti, (task, fn) in enumerate(TASKS.items()):
            rng = random.Random(a.seed + 1000 * ti + {"train": 0, "validation": 1, "test": 2}[split])
            made, tries = 0, 0
            while made < n and tries < n * 50:
                tries += 1
                q, ans, diff = fn(rng, split)
                key = norm(q)
                if key in seen:
                    continue
                seen[key] = split
                rows.append({
                    "sample_id": f"{split}-{task}-{made:04d}",
                    "split": split,
                    "task_category": task,
                    "difficulty": diff,
                    "system": SYSTEM,
                    "input": q,
                    "reference_answer": ans,
                    "teacher_output": None,
                    "teacher_model": None,
                    "teacher_revision": None,
                    "verification_result": None,
                    "source": "genesis_programmatic_task_generator_v1",
                    "license": "CC0-1.0 (self-constructed)",
                    "quality_score": None,
                    "dedup_key": h(key),
                })
                made += 1
        counts[split] = len(rows)
        with open(os.path.join(a.out, f"{split}.inputs.jsonl"), "w") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    # leakage check: exact normalized overlap between splits
    sets = {}
    for split in counts:
        sets[split] = {json.loads(l)["dedup_key"] for l in open(os.path.join(a.out, f"{split}.inputs.jsonl"))}
    overlap = {f"{x}&{y}": len(sets[x] & sets[y]) for x in sets for y in sets if x < y}
    summary = {"seed": a.seed, "counts": counts, "cross_split_exact_overlap": overlap, "tasks": list(TASKS)}
    json.dump(summary, open(os.path.join(a.out, "build_summary.json"), "w"), indent=1)
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
