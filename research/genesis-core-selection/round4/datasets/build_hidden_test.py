#!/usr/bin/env python3
"""Build a NEW hidden test set for Round4 final evaluation.

Does not reuse round2/round3 test.inputs.jsonl for claims.
Generates program-verifiable items with unseen templates / ranges.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
from pathlib import Path


SYSTEM = (
    "You are a careful assistant. Solve the problem. "
    "Put the final answer on its own line as: Answer: <value>"
)


def sid(tag: str, payload: str) -> str:
    return tag + "_" + hashlib.sha1(payload.encode()).hexdigest()[:12]


def math_add(rng: random.Random, lo: int, hi: int):
    a, b = rng.randint(lo, hi), rng.randint(lo, hi)
    q = f"Compute {a} + {b}."
    return {
        "task_category": "math_word_add",
        "difficulty": "easy" if hi <= 100 else "medium",
        "input": q,
        "reference_answer": str(a + b),
        "test_subset": "unseen_number_range" if lo >= 1000 else "in_distribution",
    }


def math_sub(rng: random.Random, lo: int, hi: int):
    a, b = rng.randint(lo, hi), rng.randint(lo, hi)
    if a < b:
        a, b = b, a
    q = f"What is {a} minus {b}?"
    return {
        "task_category": "math_word_sub",
        "difficulty": "easy",
        "input": q,
        "reference_answer": str(a - b),
        "test_subset": "unseen_template",
    }


def logic_order(rng: random.Random, n: int = 4):
    names = rng.sample(
        ["Amy", "Ben", "Cara", "Dan", "Eve", "Fay", "Gus", "Han", "Ivy", "Jay"], n
    )
    heights = list(range(150, 150 + n))
    rng.shuffle(heights)
    pairs = list(zip(names, heights))
    pairs_sorted = sorted(pairs, key=lambda x: -x[1])
    desc = ", ".join(f"{n} is {h} cm" for n, h in pairs)
    ask = pairs_sorted[1][0]  # second tallest
    q = f"People and heights: {desc}. Who is the second tallest?"
    return {
        "task_category": "logic_ordering",
        "difficulty": "medium",
        "input": q,
        "reference_answer": ask,
        "test_subset": "in_distribution",
    }


def code_print(rng: random.Random):
    x, y = rng.randint(2, 40), rng.randint(2, 40)
    op = rng.choice(["+", "-", "*"])
    val = {"+": x + y, "-": x - y, "*": x * y}[op]
    q = f"What does this print?\n```\nx = {x}\ny = {y}\nprint(x {op} y)\n```"
    return {
        "task_category": "code_output",
        "difficulty": "easy",
        "input": q,
        "reference_answer": str(val),
        "test_subset": "in_distribution",
    }


def instruction_reverse(rng: random.Random):
    items = rng.sample(["red", "blue", "green", "yellow", "black", "white", "purple"], 4)
    q = f"Here is a list: {', '.join(items)}. Write it in reverse order, comma-separated."
    return {
        "task_category": "instruction_format",
        "difficulty": "easy",
        "input": q,
        "reference_answer": ", ".join(reversed(items)),
        "test_subset": "in_distribution",
    }


def build(n: int, seed: int):
    rng = random.Random(seed)
    makers = [
        lambda: math_add(rng, 1, 99),
        lambda: math_add(rng, 1000, 9999),
        lambda: math_sub(rng, 10, 200),
        lambda: logic_order(rng, 4),
        lambda: code_print(rng),
        lambda: instruction_reverse(rng),
    ]
    rows = []
    for i in range(n):
        item = makers[i % len(makers)]()
        payload = item["input"] + "|" + item["reference_answer"]
        rows.append(
            {
                "sample_id": sid("r4h", payload + f"|{i}"),
                "system": SYSTEM,
                "difficulty": item["difficulty"],
                "task_category": item["task_category"],
                "input": item["input"],
                "reference_answer": item["reference_answer"],
                "test_subset": item["test_subset"],
                "license": "CC0-1.0",
                "source": "genesis_round4_programmatic",
            }
        )
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, default=600)
    ap.add_argument("--seed", type=int, default=20261228)
    args = ap.parse_args()
    rows = build(args.n, args.seed)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    # also write manifest without answers for leakage checks tooling
    man = {
        "n": len(rows),
        "seed": args.seed,
        "by_subset": {},
        "sha256_inputs_only": None,
    }
    from collections import Counter
    import hashlib

    man["by_subset"] = dict(Counter(r["test_subset"] for r in rows))
    blob = "\n".join(r["input"] for r in rows).encode()
    man["sha256_inputs_only"] = hashlib.sha256(blob).hexdigest()
    Path(args.out + ".manifest.json").write_text(json.dumps(man, indent=2), encoding="utf-8")
    print(json.dumps(man, indent=2))


if __name__ == "__main__":
    main()
