from pathlib import Path
import json, sys, re, collections

root = Path(__file__).resolve().parents[1] / "round2"
sys.path.insert(0, str(root / "evaluation"))
from verify2 import verify_content


def read(f):
    return [json.loads(l) for l in (root / "datasets" / f).read_text().splitlines()]


def build():
    a = read("groups/group_A.jsonl")
    e = read("groups/group_E.jsonl")
    d = read("groups/group_D.jsonl")
    ok = collections.defaultdict(list)
    for r in d:
        if verify_content(r["completion"], r["reference_answer"], r["task_category"])[
            "correct"
        ]:
            ok[r["sample_id"]].append(r)
    assert len(ok) == 843 and sum(map(len, ok.values())) == len(e) == 1387
    assert [r for rows in ok.values() for r in rows] == e
    g = []
    h = []
    i = []
    j = []
    eq = collections.Counter()
    for r in a:
        sid = r["sample_id"]
        verified = ok.get(sid, [])
        if verified:
            g.append(r)
            t = verified[0]
            assert t["input"] == r["input"]
            ans = verify_content(
                t["completion"], r["reference_answer"], r["task_category"]
            )["extracted"]
            assert ans == r["reference_answer"].lower()
            h.append(
                dict(
                    r,
                    completion="Answer: "
                    + (
                        r["reference_answer"]
                        if r["task_category"] == "logic_ordering"
                        else ans
                    ),
                )
            )
            i.append(h[-1])
        else:
            i.append(r)
        explanation = ""
        if r["task_category"] in ["math_word_add", "math_word_mul", "code_output"]:
            nums = re.findall(r"\d+", r["input"])
            if len(nums) == 2 and "print(x - y)" not in r["input"]:
                x, y = map(int, nums)
                op = (
                    "+"
                    if r["task_category"] == "math_word_add" or "+" in r["input"]
                    else "*"
                )
                val = x + y if op == "+" else x * y
                for t in verified:
                    for a1, o, b1, c1 in re.findall(
                        r"(?<![\d.-])(\d+)\s*([+*×])\s*(\d+)\s*=\s*(\d+)(?!\d)",
                        t["completion"],
                    ):
                        if (int(a1), o.replace("×", "*"), int(b1), int(c1)) == (
                            x,
                            op,
                            y,
                            val,
                        ) and str(val) == r["reference_answer"]:
                            explanation = f"{x} {op} {y} = {val}\n"
                            break
                    if explanation:
                        break
        if explanation:
            eq[r["task_category"]] += 1
        j.append(dict(r, completion=explanation + r["completion"]))
    assert h == g and i == a
    return dict(A=a, G=g, H=h, I=i, J=j), dict(
        equations=dict(eq),
        missing=dict(
            collections.Counter(
                r["task_category"] for r in a if r["sample_id"] not in ok
            )
        ),
        double=sum(len(v) == 2 for v in ok.values()),
    )


if __name__ == "__main__":
    groups, stats = build()
    print(stats)
