"""Cache frozen causal features. Score exact greedy sequences, including EOS."""

import sys, json, time, hashlib
from pathlib import Path
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from build import build, read

torch.set_num_threads(6)
folder = Path(sys.argv[1])
assert (
    hashlib.sha256((folder / "model.safetensors").read_bytes()).hexdigest()
    == "5af571cbf074e6d21a03528d2330792e532ca608f24ac70a143f6b369968ab8c"
)
tok = AutoTokenizer.from_pretrained(folder, local_files_only=True)
lm = (
    AutoModelForCausalLM.from_pretrained(folder, local_files_only=True)
    .eval()
    .requires_grad_(False)
)
groups, stats = build()


def seq(r):
    chat = [
        {"role": "system", "content": r["system"]},
        {"role": "user", "content": r["input"]},
    ]
    prompt = tok.apply_chat_template(chat, tokenize=True, add_generation_prompt=True)
    tail = tok.encode(r["completion"], add_special_tokens=False) + [tok.eos_token_id]
    assert len(prompt) + len(tail) <= 512
    return prompt, tail


entries = {}


def add(r):
    row = seq(r)
    key = tuple(row[0] + row[1])
    if key not in entries:
        entries[key] = len(entries), row
    return entries[key][0]


idx = {g: [add(r) for r in rows] for g, rows in groups.items()}
num_train = len(entries)
for split in ["validation", "test"]:
    idx[split] = [
        add(dict(r, completion="Answer: " + r["reference_answer"]))
        for r in read(split + ".inputs.jsonl")
    ]
    assert min(idx[split]) >= num_train
vocab = sorted({i for j, (p, c) in entries.values() if j < num_train for i in c})
items = sorted(entries.values(), key=lambda x: sum(map(len, x[1])))
ptr = Path("cache")
ptr.mkdir(exist_ok=True)
features = [None] * len(items)
start = time.time()
with torch.inference_mode():
    for i in range(0, len(items), 24):
        batch = items[i : i + 24]
        padded = torch.nn.utils.rnn.pad_sequence(
            [torch.tensor(p + c[:-1]) for j, (p, c) in batch], batch_first=True
        )
        h = lm.base_model(padded, use_cache=False).last_hidden_state
        for vec, (j, (p, c)) in zip(h, batch):
            features[j] = (
                vec[len(p) - 1 : len(p) + len(c) - 1].clone(),
                torch.tensor(c),
                len(p),
            )
        if i % 240 == 0:
            print(i, len(items), round(time.time() - start, 1), flush=True)
    X = torch.cat([f[0] for f in features])
    W = lm.lm_head.weight
    rest = []
    for z in X.split(256):
        logits = z @ W.T
        logits[:, vocab] = -torch.inf
        rest.append(logits.amax(1))
    torch.save(
        dict(
            features=features,
            rest=torch.cat(rest),
            w=W[vocab].clone(),
            vocab=vocab,
            idx=idx,
        ),
        ptr / "f.pt",
    )
print("cached", X.shape, len(vocab), time.time() - start)
