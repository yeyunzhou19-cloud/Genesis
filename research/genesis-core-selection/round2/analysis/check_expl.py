import json, collections
D="/workspace/genesis/research/genesis-core-selection/round2/datasets/groups/"
rows={g:[json.loads(l) for l in open(D+f"group_{g}.jsonl")] for g in "ABCDEF"}
def has_expl(c):
    lines=[l.strip() for l in c.strip().splitlines() if l.strip()]
    non=[l for l in lines if not l.lower().startswith("answer:")]
    return len(non)>0
for g in "CDEF":
    by=collections.defaultdict(lambda:[0,0])
    for x in rows[g]:
        k=(x["task_category"], x["teacher_model"])
        by[k][0]+=1; by[k][1]+=has_expl(x["completion"])
    print(g)
    for k,v in sorted(by.items()): print("  ",k, "rows",v[0],"with_explanation_text",v[1])
# C vs B identical?
b={x["sample_id"]:x["completion"] for x in rows["B"]}
same=collections.Counter()
for x in rows["C"]:
    same[(x["task_category"], x["completion"].strip()==b[x["sample_id"]].strip())]+=1
print("C identical to B by task:", sorted(same.items()))
lens={g: sum(len(x["completion"].split()) for x in rows[g])/len(rows[g]) for g in "ABCDEF"}
print("avg words per completion", lens)
