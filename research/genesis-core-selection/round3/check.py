"""Audit coverage, seed grid and headline scores without model weights."""

import json, statistics, collections
from pathlib import Path
from build import build, read, verify_content


def load(file):
    return json.loads(Path(file + ".json").read_text())


groups, stats = build()
pilot = load("pilot")
gaps = load("gaps")
results = load("results")
old = collections.defaultdict(list)
for row in read("groups/group_D.jsonl"):
    old[row["sample_id"]].append(
        verify_content(
            row["completion"], row["reference_answer"], row["task_category"]
        )["correct"]
    )
for r in pilot + gaps:
    assert old[r["id"]] == r["old"]
assert len(set(x["id"] for x in pilot)) == len(pilot) == 100
assert {r["id"] for r in gaps} == {k for k, v in old.items() if not any(v)}
assert len(gaps) == 157
new = sum(x["content"] for x in gaps)
assert new == results["data"]["added_by_K"]
print(
    "Pilot, content / strict / newly covered:",
    sum(x["content"] for x in pilot),
    sum(x["strict"] for x in pilot),
    sum(x["content"] and not any(x["old"]) for x in pilot),
)
print("Gaps, recovered / total:", new, len(gaps))
repeat = {r["id"]: r["content"] for r in pilot if not any(r["old"])}
print(
    "Overlapping cases with changed grades:",
    sum(r["id"] in repeat and r["content"] != repeat[r["id"]] for r in gaps),
)
rows = results["results"]
assert len(rows) == 70
for g in ["A", "G", "weighted", "J", "random", "matched", "K"]:
    for mode in ["epochs", "tokens"]:
        sub = [r for r in rows if r["group"] == g and r["mode"] == mode]
        assert [r["seed"] for r in sub] == list(range(42, 47))
        for r in sub:
            if mode == "tokens":
                assert 145288 - 512 < r["tokens"] <= 145288
            for split, n in [("test", 1080), ("validation", 150)]:
                d = r[split]
                assert d["n"] == n and [
                    sum(t) for t in zip(*d["subgroups"].values())
                ] == [d["correct"], n]
        print(
            g,
            mode,
            *[
                round(
                    100 * statistics.mean(r[s]["correct"] / r[s]["n"] for r in sub), 2
                )
                for s in ("validation", "test")
            ]
        )
