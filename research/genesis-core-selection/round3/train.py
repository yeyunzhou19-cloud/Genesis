"""Frozen SmolLM2, train only residual rows of output projection for train vocabulary."""

import time, json, statistics, math, random, collections
from pathlib import Path
import torch
from build import build, read

torch.set_num_threads(3)
data = torch.load("cache/f.pt", weights_only=True)
vocab = data["vocab"]
idx = data["idx"]
groups, stats = build()
assert idx["G"] == idx["H"] and idx["A"] == idx["I"]
by_id = {r["sample_id"]: i for r, i in zip(groups["A"], idx["A"])}
idx["weighted"] = [by_id[r["sample_id"]] for r in read("groups/group_E.jsonl")]
# K uses canonical gold targets on the union of verified teacher coverage.
gaps = json.loads(Path("gaps.json").read_text())
known = set(idx["G"])
assert len(gaps) == 157 and {by_id[x["id"]] for x in gaps} == set(idx["A"]) - known
extra = {by_id[x["id"]] for x in gaps if x["content"]}
idx["K"] = [i for i in idx["A"] if i in known | extra]
stats["added_by_K"] = len(extra)
X = torch.cat([x for x, y, k in data["features"]])
labels = torch.cat([y for x, y, k in data["features"]])
W = data["w"]
outside = data["rest"]
frozen_ids = torch.load("cache/winners.pt", weights_only=True)
row_ids = torch.tensor(vocab)
lens = [(k + len(y), len(y)) for x, y, k in data["features"]]
look = torch.full((int(max(max(vocab), int(labels.max()))) + 1,), -1, dtype=torch.long)
look[vocab] = torch.arange(len(vocab))
Y = look[labels]
spans = torch.arange(len(Y)).split([l for _, l in lens])
cases = {s: read(s + ".inputs.jsonl") for s in ("validation", "test")}
evalset = {}
for s, rows in cases.items():
    sel = idx[s]
    tokens = torch.cat([spans[z] for z in sel])
    sizes = torch.tensor([lens[z][1] for z in sel])
    evalset[s] = tokens, torch.arange(len(sel)).repeat_interleave(sizes), sizes


@torch.no_grad()
def evaluate(delta, s):
    tokens, owners, sizes = evalset[s]
    scores = X[tokens] @ (W + delta).T
    mx, p = scores.max(1)
    best = torch.where(mx > outside[tokens], row_ids[p], frozen_ids[tokens])
    best = torch.where(
        mx == outside[tokens], torch.minimum(row_ids[p], frozen_ids[tokens]), best
    )
    right = best == labels[tokens]
    success = torch.zeros_like(sizes).scatter_add_(0, owners, right.long()) == sizes
    offset = torch.arange(len(tokens)) - (sizes.cumsum(0) - sizes)[owners]
    assert (
        labels[tokens[offset == 0]].eq(21350).all()
        and labels[tokens[offset == 1]].eq(42).all()
    )
    conditional = (
        torch.zeros_like(sizes).scatter_add_(0, owners, (right | (offset < 2)).long())
        == sizes
    )
    subgroups = {}
    for key, r in zip(success.tolist(), cases[s]):
        label = r.get("test_subset", r["task_category"])
        cell = subgroups.setdefault(label, [0, 0])
        cell[0] += key
        cell[1] += 1
    return dict(
        correct=int(success.sum()),
        n=len(success),
        after_prefix=int(conditional.sum()),
        subgroups=subgroups,
    )


budget = 145288


def fit(g, seed, mode):
    start = time.monotonic()
    rand = torch.Generator().manual_seed(seed)
    rng = random.Random(seed + 10000)
    if g == "random":
        pool = sorted(rng.sample(idx["A"], len(idx["G"])))
    elif g == "matched":
        counts = collections.Counter(r["task_category"] for r in groups["G"])
        pool = sorted(
            i
            for cat, n in counts.items()
            for i in rng.sample(
                [
                    by_id[r["sample_id"]]
                    for r in groups["A"]
                    if r["task_category"] == cat
                ],
                n,
            )
        )
    else:
        pool = idx[g]
    plan = []
    used = 0
    while True:
        for k in torch.randperm(len(pool), generator=rand).tolist():
            j = pool[k]
            size = lens[j][0]
            if mode == "tokens" and used + size > budget:
                break
            plan.append(j)
            used += size
        else:
            if mode == "tokens":
                continue
        break
    delta = torch.zeros_like(W, requires_grad=True)
    opt = torch.optim.AdamW([delta], lr=0.0008, weight_decay=0.01)
    nsteps = math.ceil(len(plan) / 16)
    for step, startpos in enumerate(range(0, len(plan), 16)):
        t = torch.cat([spans[j] for j in plan[startpos : startpos + 16]])
        assert (Y[t] >= 0).all()
        logits = X[t] @ (W + delta).T
        loss = (
            torch.logaddexp(logits.logsumexp(1), base_rest[t])
            - logits.gather(1, Y[t, None]).flatten()
        ).mean()
        opt.zero_grad()
        loss.backward()
        opt.param_groups[0]["lr"] = (
            0.0008
            * min(1, (step + 1) / 5)
            * 0.5
            * (1 + math.cos(math.pi * step / nsteps))
        )
        opt.step()
    return dict(
        group=g,
        seed=seed,
        mode=mode,
        examples=len(plan),
        unique=len(set(plan)),
        steps=nsteps,
        tokens=used,
        supervised=sum(lens[j][1] for j in plan),
        seconds=round(time.monotonic() - start, 3),
        **{s: evaluate(delta, s) for s in cases}
    )


base_rest = torch.load("cache/logsum.pt", weights_only=True)
report = dict(
    data=stats,
    trained_parameters=W.numel(),
    base={s: evaluate(torch.zeros_like(W), s) for s in cases},
    results=[],
)
for g in ["A", "G", "weighted", "J", "random", "matched", "K"]:
    for mode in ["epochs", "tokens"]:
        results = [fit(g, seed, mode) for seed in range(42, 47)]
        report["results"].extend(results)
        print(
            g,
            mode,
            [
                (k, round(statistics.mean(r[k] for r in results), 1))
                for k in ["tokens", "supervised", "unique"]
            ],
            [(s, [r[s]["correct"] for r in results]) for s in cases],
            flush=True,
        )
Path("results.json").write_text(json.dumps(report, separators=(",", ":")) + "\n")
