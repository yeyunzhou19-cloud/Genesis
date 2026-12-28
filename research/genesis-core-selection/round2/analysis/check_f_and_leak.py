import json, re, sys, collections
sys.path.insert(0, "/workspace/genesis/research/genesis-core-selection/round2/evaluation")
from verify2 import verify_content
B="/workspace/genesis/research/genesis-core-selection/round2/datasets/"
F=[json.loads(l) for l in open(B+"groups/group_F.jsonl")]
bad=[]
for x in F:
    body=x["completion"].rsplit("\nAnswer: ",1)[0]
    nums=re.findall(r"-?\d+", body)
    # the explanation must contain the reference
    if x["reference_answer"].lower() not in body.lower(): bad.append((x["sample_id"], x["completion"]))
    if not verify_content(x["completion"], x["reference_answer"], x["task_category"])["correct"]: bad.append((x["sample_id"],"verify"))
print("F rows", len(F), "F explanation problems", len(bad), bad[:3])
print("F teacher_model set", {x["teacher_model"] for x in F})
def norm(s): return re.sub(r"\s+"," ",s.strip().lower())
tr={norm(json.loads(l)["input"]) for l in open(B+"train.inputs.jsonl")}
va={norm(json.loads(l)["input"]) for l in open(B+"validation.inputs.jsonl")}
te=[json.loads(l) for l in open(B+"test.inputs.jsonl")]
print("test overlap train", sum(norm(r["input"]) in tr for r in te), "test overlap val", sum(norm(r["input"]) in va for r in te), "val overlap train", len(va & tr))
print("test dup inputs", len(te)-len({norm(r["input"]) for r in te}))
# group questions equal train questions
train_ids={json.loads(l)["sample_id"] for l in open(B+"train.inputs.jsonl")}
for g in "ABCDEF":
    ids={json.loads(l)["sample_id"] for l in open(B+f"groups/group_{g}.jsonl")}
    print(g, "subset of train", ids<=train_ids, "n", len(ids))
