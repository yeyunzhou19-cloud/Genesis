"""S33: lagged agreement alarms."""

from collections import Counter
from pathlib import Path

import torch

from benchmarks.replay import EXP, books, model
from experiments.s31.study import SEEDS, feedback, prepare
from genesis.drift import Agreement
from genesis.evaluation import save
from genesis.revision import decide, network, propose

ROOT = Path(__file__).resolve().parent
CUT = 32


def predict(p, policy, blocks):
    draft, alt, z = propose(p, sum(blocks))
    return decide(draft, alt, policy(z))


@torch.no_grad()
def run():
    torch.set_num_threads(1)
    net = model("ctm")
    docs = dict(books(EXP / "s18"))
    train = [d for k, d in docs.items() if k not in (23950, 25327, 24032)]
    vocab = ["<unk>"] + [c for c, _ in Counter("".join(train)).most_common(1999)]
    ids = {c: i for i, c in enumerate(vocab)}

    weights = torch.load(EXP / "s30/reviewers.pt", weights_only=True)
    policies = {}
    for seed in SEEDS:
        policy = network()
        policy.load_state_dict(weights[seed][1])
        policies[seed] = policy.eval()
    rows, signals = [], []
    for book, doc in [*books(EXP / "s19"), (23950, docs[23950]), (25327, docs[25327])]:
        mem, batch = prepare(doc, ids)
        detectors = {}
        for j, b in enumerate(batch.split(16)):
            x, y = b[:, :-1], b[:, 1:].flatten()
            p = (
                net(x, torch.tensor([1, 2]).repeat(len(x), 32))
                .flatten(0, 1)
                .softmax(-1)
            )
            anchor, B, C = [feedback(m, x, p) for m in mem]
            noise = torch.zeros_like(p).scatter_(1, p.topk(3, 1).indices[:, 1:2], 1.0)
            idx = torch.arange(len(p))
            fragment = j * 16 + idx // 64
            burst = ((fragment >= 64) & (fragment < 80))[:, None]
            partial = (idx % 4 != 3)[:, None]
            known = y != 0
            firsts = {
                seed: predict(p, policy, [anchor]) for seed, policy in policies.items()
            }
            for case, left, right in [
                ("clean", B, C),
                ("switch", noise, noise) if j * 16 >= CUT else ("switch", B, C),
                ("burst", torch.where(burst, noise, B), torch.where(burst, noise, C)),
                (
                    "partial",
                    noise,
                    torch.where(
                        partial,
                        noise,
                        torch.zeros_like(p).scatter_(
                            1, p.topk(3, 1).indices[:, 2:3], 1.0
                        ),
                    ),
                )
                if j * 16 >= CUT
                else ("partial", B, C),
                ("memory_copy", B, B) if j * 16 >= CUT else ("memory_copy", B, C),
            ]:
                if case not in detectors:
                    detectors[case] = Agreement()
                a, best = left.topk(2, 1), right.topk(2, 1)
                joint = (a.values[:, 0] > a.values[:, 1]) & (
                    best.values[:, 0] > best.values[:, 1]
                )
                matches = joint & (a.indices[:, 0] == best.indices[:, 0])
                alarms = []
                for i, (m, n) in enumerate(
                    torch.stack([matches, joint], 1).reshape(-1, 64, 2).sum(1).tolist()
                ):
                    alarm = detectors[case].step(m, n)
                    alarms.append(alarm)
                    signals.append(
                        {
                            "book": book,
                            "fragment": j * 16 + i,
                            "case": case,
                            "matches": m,
                            "joint": n,
                            "alarm": int(alarm),
                        }
                    )
                if j * 16 < CUT:
                    continue
                mask = torch.tensor(alarms).repeat_interleave(64)
                for seed, policy in policies.items():
                    first = firsts[seed]
                    evidence = [anchor, left, right]
                    candidate = predict(p, policy, evidence)
                    support = sum(
                        (m.gather(1, candidate[:, None]).flatten() > 0).long()
                        for m in evidence
                    )
                    raw = torch.where(support >= 2, candidate, first)
                    for mode, out in [
                        ("id", raw),
                        ("guard", torch.where(mask, first, raw)),
                    ]:
                        hit = out == y
                        before = first == y
                        counts = (
                            torch.stack(
                                [
                                    known,
                                    known & hit,
                                    known & before,
                                    known & ~before & hit,
                                    known & before & ~hit,
                                ],
                                1,
                            )
                            .reshape(-1, 64, 5)
                            .sum(1)
                        )
                        for i, (n, h, base, f, l) in enumerate(counts.tolist()):
                            rows.append(
                                {
                                    "book": book,
                                    "fragment": j * 16 + i,
                                    "seed": seed,
                                    "case": case,
                                    "mode": mode,
                                    "known": n,
                                    "correct": h,
                                    "baseline": base,
                                    "fixed": f,
                                    "broken": l,
                                }
                            )
        print(book, flush=True)
    save(ROOT / "signals.csv", signals)
    save(ROOT / "fragments.csv", rows)


if __name__ == "__main__":
    run()
