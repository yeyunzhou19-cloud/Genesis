"""Principle-guided single revision with a frozen S24 CTM."""

from pathlib import Path
from collections import Counter
import torch
import numpy as np
from benchmarks.replay import model, books, EXP
from genesis.memory import Memory, keys
from genesis.evaluation import save
from genesis.revision import propose, decide, train_critic, train_policy

ROOT = Path(__file__).resolve().parent
SEEDS = (30, 31, 32)


@torch.no_grad()
def extract(net, doc, ids):
    tokens = [ids.get(c, 0) for c in doc[: 16384 + 128 * 65]]
    mem = Memory(4096)
    for i in range(2, 16384):
        prefix = tokens[max(0, i - 5) : i]
        if tokens[i] and any(keys(prefix)):
            mem.write(prefix, tokens[i])
        if mem.version == 8192:
            break
    assert mem.version == 8192
    batch = torch.tensor(tokens[16384:]).reshape(128, 65)
    rows = []
    for b in batch.split(16):
        x = b[:, :-1]
        p = net(x, torch.tensor([1, 2]).repeat(len(b), 32)).flatten(0, 1).softmax(-1)
        votes = torch.zeros_like(p)
        for j, seq in enumerate(x.tolist()):
            for i in range(1, 65):
                for c, n in mem.read(seq[max(0, i - 5) : i]).items():
                    votes[64 * j + i - 1, c] = n
        draft, alt, feat = propose(p, votes)
        rows.append((draft, alt, feat, b[:, 1:].flatten()))
    return tuple(torch.cat(v) for v in zip(*rows))


def eligible(rows):
    d, a, x, y = rows
    idx = (d != a) & (y != 0)
    gain = (a == y).float() - (d == y).float()
    return x[idx], gain[idx]


def run():
    torch.set_num_threads(1)
    net = model("ctm")
    train = {k: d for k, d in books(EXP / "s18") if k not in (23950, 25327, 24032)}
    vocab = ["<unk>"] + [
        c for c, _ in Counter("".join(train.values())).most_common(1999)
    ]
    ids = {c: i for i, c in enumerate(vocab)}
    ishan = torch.tensor([len(c) == 1 and "一" <= c <= "鿿" for c in vocab])
    test = dict(books(EXP / "s19"))
    assert train.keys().isdisjoint(test)
    split = list(train)[:8]
    cx, cy, px = [], [], []
    manifest = []
    for k, d in train.items():
        rows = extract(net, d, ids)
        if k in split:
            x, g = eligible(rows)
            cx.append(x)
            cy.append(g)
        else:
            draft, alt, features, _ = rows
            x = features[draft != alt]
            px.append(x)
        manifest.append(
            dict(book=k, role="critic" if k in split else "policy", examples=len(x))
        )
        print(manifest[-1], flush=True)
    models = {}
    for seed in SEEDS:
        torch.manual_seed(seed)
        critic = train_critic(torch.cat(cx), torch.cat(cy))
        policy = train_policy(torch.cat(px), critic)
        models[seed] = (critic, policy)
    torch.save(
        {seed: [m.state_dict() for m in pair] for seed, pair in models.items()},
        ROOT / "reviewers.pt",
    )
    fragments = []
    for k, doc in test.items():
        d, a, x, y = extract(net, doc, ids)
        manifest.append(dict(book=k, role="test", examples=len(y)))
        han = ishan[y]
        known = y != 0
        predictions = {"draft": d, "blend": a, "rule": decide(d, a, x[:, 3] - 0.5)}
        for seed, (critic, policy) in models.items():
            with torch.no_grad():
                predictions[f"critic{seed}"] = decide(d, a, critic(x))
                predictions[f"policy{seed}"] = decide(d, a, policy(x))
        for name, out in predictions.items():
            change = out != d
            assert not (change & ((out != a) | (out == 0))).any()
            stats = dict(
                known=known,
                correct=known & (out == y),
                han=han,
                hits=han & (out == y),
                edits=known & change,
                fixes=known & change & (out == y),
                damage=known & change & (d == y),
            )
            byfrag = {key: v.view(128, 64).sum(1).tolist() for key, v in stats.items()}
            for i in range(128):
                fragments.append(
                    dict(
                        book=k,
                        fragment=i,
                        mode=name,
                        **{key: v[i] for key, v in byfrag.items()},
                    )
                )
    save(ROOT / "split.csv", manifest)
    save(ROOT / "fragments.csv", fragments)
    summarize(fragments)


def summarize(rows):
    summary = []
    names = list(dict.fromkeys(r["mode"] for r in rows))
    rng = np.random.default_rng(30)
    draws = np.hstack(
        [
            rng.integers(128, size=(10000, 128)),
            128 + rng.integers(128, size=(10000, 128)),
        ]
    )
    for name in names:
        group = [r for r in rows if r["mode"] == name]
        n, c, h, k, e, f, b = [
            sum(r[key] for r in group)
            for key in ("known", "correct", "han", "hits", "edits", "fixes", "damage")
        ]
        hits = np.array([r["hits"] for r in group])
        denom = np.array([r["han"] for r in group])
        if name == "draft":
            baseline = hits
            correct = c
        assert c - correct == f - b
        lo, hi = np.quantile(
            100 * (hits - baseline)[draws].sum(1) / denom[draws].sum(1), [0.025, 0.975]
        )
        summary.append(
            dict(
                mode=name,
                known=n,
                correct=c,
                known_pct=round(100 * c / n, 5),
                han=h,
                hits=k,
                han_pct=round(100 * k / h, 5),
                edits=e,
                fixes=f,
                damage=b,
                net=f - b,
                low=round(lo, 5),
                high=round(hi, 5),
            )
        )
    save(ROOT / "summary.csv", summary)


if __name__ == "__main__":
    run()
