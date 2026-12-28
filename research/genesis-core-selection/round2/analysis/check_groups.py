import json, collections
D="/workspace/genesis/research/genesis-core-selection/round2/datasets/groups/"
rows={g:[json.loads(l) for l in open(D+f"group_{g}.jsonl")] for g in "ABCDEF"}
bad=0
for x in rows["F"]:
    c=x["completion"]
    if not c.endswith("Answer: "+x["reference_answer"]) or c.count("\n")<1: bad+=1
print("F bad",bad, "F sources", collections.Counter(x["target_source"] for x in rows["F"]))
print("F teachers", collections.Counter(x["teacher_model"] for x in rows["F"]))
print(collections.Counter(x["task_category"] for x in rows["F"]))
for t in sorted({x["task_category"] for x in rows["F"]}):
    x=next(r for r in rows["F"] if r["task_category"]==t)
    sid=x["sample_id"]
    print("----",t,sid)
    print("Q:",x["input"][:300])
    for g in "ABCDEF":
        ys=[r for r in rows[g] if r["sample_id"]==sid]
        for y in ys:
            print(f"[{g}]",repr(y["completion"][:500]))
# check same question sets
for g in "ABCDEF":
    print(g, len(rows[g]), len({r["sample_id"] for r in rows[g]}))
