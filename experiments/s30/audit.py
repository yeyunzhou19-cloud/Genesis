"""Counterfactual advice stress test. Advice is always the second CTM choice."""

import csv
import numpy as np
from .study import ROOT, EXP, books, model, Counter, torch, save, SEEDS
from genesis.revision import network, propose, decide, source_votes


def paired():
    with (ROOT / "fragments.csv").open(encoding="utf-8") as f:
        records = list(csv.DictReader(f))
    rng = np.random.default_rng(30)
    draws = np.hstack(
        [
            rng.integers(128, size=(10000, 128)),
            128 + rng.integers(128, size=(10000, 128)),
        ]
    )
    rows = []
    for metric, total in [("correct", "known"), ("hits", "han")]:
        groups = {}
        for r in records:
            groups.setdefault(r["mode"], []).append((int(r[metric]), int(r[total])))
        for seed in SEEDS:
            policy = f"policy{seed}"
            a, n = np.array(groups[policy]).T
            for other in ("draft", "blend", f"critic{seed}"):
                b, m = np.array(groups[other]).T
                assert np.array_equal(n, m)
                lo, hi = np.quantile(
                    100 * (a - b)[draws].sum(1) / n[draws].sum(1), [0.025, 0.975]
                )
                rows.append(
                    dict(
                        policy=policy,
                        other=other,
                        metric=metric,
                        delta=100 * (a - b).sum() / n.sum(),
                        low=lo,
                        high=hi,
                    )
                )
    save(ROOT / "paired.csv", rows)


@torch.no_grad()
def audit():
    torch.set_num_threads(1)
    net = model("ctm")
    train = [doc for k, doc in books(EXP / "s18") if k not in (23950, 25327, 24032)]
    ids = {
        c: i for i, (c, _) in enumerate(Counter("".join(train)).most_common(1999), 1)
    }
    saved = torch.load(ROOT / "reviewers.pt", weights_only=True)
    reviewers = {}
    for seed, pair in saved.items():
        for name, state in zip(("critic", "policy"), pair, strict=True):
            m = network()
            m.load_state_dict(state)
            reviewers[f"{name}{seed}"] = m.eval()
    batch = torch.stack(
        [
            torch.tensor(
                [ids.get(c, 0) for c in doc[16384 : 16384 + 128 * 65]]
            ).reshape(128, 65)
            for _, doc in books(EXP / "s19")
        ]
    ).flatten(0, 1)
    counts = {}
    for b in batch.split(16):
        p = (
            net(b[:, :-1], torch.tensor([1, 2]).repeat(16, 32))
            .flatten(0, 1)
            .softmax(-1)
        )
        y = b[:, 1:].flatten()
        advice = p.topk(2, dim=1).indices[:, 1]
        for copies in (1, 8):
            votes = torch.zeros_like(p).scatter_(1, advice[:, None], float(copies))
            d, a, x = propose(p, votes)
            eligible = (y != 0) & (advice != 0)
            right = eligible & (d == y)
            helpful = eligible & (advice == y)
            outputs = {name: decide(d, a, m(x)) for name, m in reviewers.items()}
            outputs["blend"] = a
            votes = source_votes(p, [("source", advice)] * copies)
            _, safe, features = propose(p, votes)
            for name, m in reviewers.items():
                outputs[name + "_dedup"] = decide(d, safe, m(features))
            for name, out in outputs.items():
                follow = out == advice
                counts.setdefault((copies, name), np.zeros(4, dtype=int))[:] += (
                    np.array(
                        [
                            int(v.sum())
                            for v in (right, right & follow, helpful, helpful & follow)
                        ]
                    )
                )
    save(
        ROOT / "pressure.csv",
        [
            dict(copies=c, mode=m, correct_drafts=n, misled=b, helpful=h, fixed=f)
            for (c, m), (n, b, h, f) in counts.items()
        ],
    )


if __name__ == "__main__":
    paired()
    audit()
