"""S31: isolate revision history from additional evidence."""

import csv
from collections import Counter
from pathlib import Path
import numpy as np
import torch
from benchmarks.replay import books, EXP, model
from genesis.memory import Memory, keys
from genesis.review import review, corroborate
from genesis.revision import network, decide, propose
from genesis.evaluation import save

ROOT = Path(__file__).resolve().parent
SEEDS = (30, 31, 32)


def prepare(doc, ids):
    tokens = [ids.get(c, 0) for c in doc[: 16384 + 128 * 65]]
    records = []
    for i in range(2, 16384):
        prefix = tokens[max(0, i - 5) : i]
        if tokens[i] and any(keys(prefix)):
            records.append((prefix, tokens[i]))
        if len(records) == 8192:
            break
    assert len(records) == 8192
    memories = []
    for lo, hi in ((4096, 8192), (2048, 4096), (0, 2048)):
        mem = Memory(hi - lo)
        for prefix, value in records[lo:hi]:
            mem.write(prefix, value)
        memories.append(mem)
    return memories, torch.tensor(tokens[16384:]).reshape(128, 65)


def feedback(mem, x, p):
    votes = torch.zeros_like(p)
    for j, row in enumerate(x.tolist()):
        for i in range(1, 65):
            for c, n in mem.read(row[max(0, i - 5) : i]).items():
                votes[64 * j + i - 1, c] = n
    return votes


def score(book, seed, offset, y, han, draft, first, previous, out, name):
    known = y != 0
    hit = out == y
    before = previous == y
    initial = draft == y
    stats = dict(
        known=known,
        correct=known & hit,
        han=han,
        hits=han & hit,
        changes=known & (previous != out),
        fixed=known & ~before & hit,
        broken=known & before & ~hit,
        recovered=known & initial & (first != y) & hit,
        lost=known & ~initial & (first == y) & ~hit,
    )
    counts = {k: v.reshape(-1, 64).sum(1).tolist() for k, v in stats.items()}
    for j in range(len(y) // 64):
        yield dict(
            book=book,
            fragment=offset + j,
            seed=seed,
            mode=name,
            **{k: v[j] for k, v in counts.items()},
        )


@torch.no_grad()
def run():
    torch.set_num_threads(1)
    net = model("ctm")
    docs = dict(books(EXP / "s18"))
    train = [d for k, d in docs.items() if k not in (23950, 25327, 24032)]
    vocab = ["<unk>"] + [c for c, _ in Counter("".join(train)).most_common(1999)]
    ids = {c: i for i, c in enumerate(vocab)}
    han = torch.tensor([len(c) == 1 and "一" <= c <= "鿿" for c in vocab])
    weights = torch.load(EXP / "s30/reviewers.pt", weights_only=True)
    policies = {}
    for seed in SEEDS:
        policy = network()
        policy.load_state_dict(weights[seed][1])
        policies[seed] = policy.eval()
    rows = []
    for book, doc in [*books(EXP / "s19"), (23950, docs[23950]), (25327, docs[25327])]:
        mem, batch = prepare(doc, ids)
        for j, b in enumerate(batch.split(16)):
            x, y = b[:, :-1], b[:, 1:].flatten()
            p = (
                net(x, torch.tensor([1, 2]).repeat(len(x), 32))
                .flatten(0, 1)
                .softmax(-1)
            )
            reports = list(enumerate(feedback(m, x, p) for m in mem))
            draft = p.argmax(1)
            # No true target is used in either candidate selection or poisoning.
            noise = torch.zeros_like(p).scatter_(1, p.topk(2, 1).indices[:, 1:2], 1.0)
            for seed, policy in policies.items():
                history = review(p, reports, policy)
                first = history[0][0]
                last = history[-1][0]
                d, a, f = propose(p, sum(v for _, v in reports))
                assert torch.equal(decide(d, a, policy(f)), last)
                cases = {"draft": (draft, draft), "r1": (draft, first)}
                cases["support"] = (first, corroborate(p, reports, policy))
                for i in (1, 2):
                    for col, label in enumerate(("r", "guard")):
                        cases[label + str(i + 1)] = (
                            history[i - 1][col],
                            history[i][col],
                        )
                for tag, extra in [
                    ("replay", [(0, noise), (0, noise)]),
                    ("isolated", [(1, noise), reports[2]]),
                    ("repeated", [(1, noise), (2, noise)]),
                ]:
                    steps = review(p, [reports[0], *extra], policy)
                    cases[tag + "_support"] = (
                        first,
                        corroborate(p, [reports[0], *extra], policy),
                    )
                    for col, suffix in enumerate(("", "_guard")):
                        cases[tag + suffix] = (first, steps[-1][col])
                for name, (prev, out) in cases.items():
                    rows.extend(
                        score(
                            book, seed, j * 16, y, han[y], draft, first, prev, out, name
                        )
                    )
        print(book, flush=True)
    save(ROOT / "fragments.csv", rows)
    summarize(rows)


def summarize(rows):
    with (EXP / "s30/fragments.csv").open(encoding="utf-8") as f:
        ref = {
            (int(r["book"]), int(r["fragment"]), r["mode"]): int(r["correct"])
            for r in csv.DictReader(f)
        }
    for r in rows:
        if r["mode"] == "r1" and r["book"] in (25124, 25248):
            assert (
                r["correct"] == ref[r["book"], r["fragment"], "policy" + str(r["seed"])]
            )
    totals = []
    pairs = []
    for split, books_ in [("original", (25124, 25248)), ("transfer", (23950, 25327))]:
        rng = np.random.default_rng(31)
        ix = np.hstack(
            [rng.integers(128, size=(10000, 128)) + offset for offset in (0, 128)]
        )
        for seed in SEEDS:
            groups = {}
            for r in rows:
                if r["book"] in books_ and r["seed"] == seed:
                    groups.setdefault(r["mode"], []).append(r)
            for name, group in groups.items():
                assert [(r["book"], r["fragment"]) for r in group] == [
                    (b, j) for b in books_ for j in range(128)
                ]
                totals.append(
                    dict(
                        split=split,
                        seed=seed,
                        mode=name,
                        **{k: sum(r[k] for r in group) for k in list(group[0])[4:]},
                    )
                )
            for left, right in [
                ("r3", "r1"),
                ("guard3", "r1"),
                ("guard3", "r3"),
                ("isolated_guard", "isolated"),
                ("repeated_guard", "repeated"),
                ("support", "r1"),
                ("isolated_support", "isolated"),
                ("repeated_support", "repeated"),
            ]:
                delta = np.array(
                    [
                        a["correct"] - b["correct"]
                        for a, b in zip(groups[left], groups[right], strict=True)
                    ]
                )
                n = np.array([r["known"] for r in groups[left]])
                lo, hi = np.quantile(
                    100 * delta[ix].sum(1) / n[ix].sum(1), [0.025, 0.975]
                )
                pairs.append(
                    dict(
                        split=split,
                        seed=seed,
                        left=left,
                        right=right,
                        net=int(delta.sum()),
                        pct=100 * delta.sum() / n.sum(),
                        low=lo,
                        high=hi,
                    )
                )
    save(ROOT / "summary.csv", totals)
    save(ROOT / "paired.csv", pairs)


if __name__ == "__main__":
    run()
