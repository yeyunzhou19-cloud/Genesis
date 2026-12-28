import json, sys
for name in sys.argv[1:]:
    outs=[json.loads(l) for l in open(f"/workspace/core-sel-work/round2/evals/{name}.outputs.jsonl")]
    print("=====", name)
    seen=set()
    for o in outs:
        if o["task_category"] in seen: continue
        seen.add(o["task_category"])
        print("--", o["task_category"], "ref=", o["reference"], "correct=", o["correct"], "label=", o["has_answer_line"])
        print(repr(o["output"][:300]))
