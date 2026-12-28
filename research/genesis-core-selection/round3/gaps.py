"""K on all previously uncovered training prompts."""

import sys, random, json, hashlib, collections, time
from pathlib import Path
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from build import read, verify_content
from verify2 import verify

folder = Path(sys.argv[1])
with (folder / "model.safetensors").open("rb") as f:
    assert (
        hashlib.file_digest(f, "sha256").hexdigest()
        == "dd924a11b4c220f385b51ffa522daea7c9f3d850e31b162bb5661df483c6d3ee"
    )
torch.set_num_threads(6)
a = read("groups/group_A.jsonl")
old = collections.defaultdict(list)


def grade(r, text, fn=verify_content):
    return fn(text, r["reference_answer"], r["task_category"])["correct"]


for r in read("groups/group_D.jsonl"):
    old[r["sample_id"]].append(grade(r, r["completion"]))
pick = [r for r in a if not any(old[r["sample_id"]])]
assert len(pick) == 157
tok = AutoTokenizer.from_pretrained(folder, local_files_only=True, padding_side="left")
model = AutoModelForCausalLM.from_pretrained(
    folder, local_files_only=True, torch_dtype=torch.bfloat16
).eval()
out = []
start = time.time()
with torch.inference_mode():
    for i in range(0, len(pick), 20):
        rows = pick[i : i + 20]
        prompts = [
            tok.apply_chat_template(
                [
                    dict(role="system", content=r["system"]),
                    dict(role="user", content=r["input"]),
                ],
                tokenize=False,
                add_generation_prompt=True,
            )
            for r in rows
        ]
        x = tok(prompts, padding=True, add_special_tokens=False, return_tensors="pt")
        y = model.generate(
            **x, do_sample=False, max_new_tokens=64, pad_token_id=tok.pad_token_id
        )[:, x.input_ids.size(1) :]
        for r, ids in zip(rows, y):
            txt = tok.decode(ids, skip_special_tokens=True)
            out.append(
                dict(
                    id=r["sample_id"],
                    old=old[r["sample_id"]],
                    content=grade(r, txt),
                    strict=grade(r, txt, verify),
                    no_eos=tok.eos_token_id not in ids.tolist(),
                )
            )
        print(
            i,
            rows[0]["task_category"],
            sum(z["content"] for z in out[i:]),
            round(time.time() - start, 1),
            flush=True,
        )
Path("gaps.json").write_text(json.dumps(out, separators=(",", ":")) + "\n")
