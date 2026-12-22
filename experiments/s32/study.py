"""S32: declared provenance and prefix-only source audits."""

from collections import Counter
from pathlib import Path
import torch
from benchmarks.replay import books, EXP, model
from genesis.lineage import select
from genesis.revision import network, propose, decide
from genesis.evaluation import save
from experiments.s31.study import SEEDS, prepare, feedback

ROOT = Path(__file__).resolve().parent
CUT = 32


def predict(p, policy, blocks):
    draft, alt, z = propose(p, sum(blocks))
    return decide(draft, alt, policy(z))


def scenarios(calibration):
    clean = ("B", "C", "b", "c")
    hidden = ("N", "N", "b", "c")
    return dict(
        clean=clean,
        copy=("N", "N", "b", "b"),
        conflict=("N", "T", "b", "b"),
        hidden=hidden,
        switch=clean if calibration else hidden,
    )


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
    rows, audits = [], []
    for book, doc in [*books(EXP / "s19"), (23950, docs[23950]), (25327, docs[25327])]:
        mem, batch = prepare(doc, ids)
        gains = Counter()
        for j, b in enumerate(batch.split(16)):
            x, y = b[:, :-1], b[:, 1:].flatten()
            p = (
                net(x, torch.tensor([1, 2]).repeat(len(x), 32))
                .flatten(0, 1)
                .softmax(-1)
            )
            anchor, B, C = [feedback(m, x, p) for m in mem]
            top = p.topk(3, 1).indices
            blocks = dict(
                B=B,
                C=C,
                N=torch.zeros_like(p).scatter_(1, top[:, 1:2], 1.0),
                T=torch.zeros_like(p).scatter_(1, top[:, 2:3], 1.0),
            )
            calibration = j * 16 < CUT
            known = y != 0
            for seed, policy in policies.items():
                first = predict(p, policy, [anchor])
                before = first == y
                cache = {(): first}
                for case, (u, v, r, t) in scenarios(calibration).items():
                    names = (u, v)
                    if calibration:
                        for i, k in enumerate(names):
                            if k not in cache:
                                cache[k] = predict(p, policy, [anchor, blocks[k]])
                            gains[seed, case, i] += int(
                                (known & (cache[k] == y)).sum() - (known & before).sum()
                            )
                        continue
                    reports = [(0, r, blocks[u]), (1, t, blocks[v])]
                    scores = {i: gains[seed, case, i] for i in range(2)}
                    if j * 16 == CUT:
                        audits.append(
                            dict(
                                book=book,
                                seed=seed,
                                case=case,
                                gain_b=scores[0],
                                gain_c=scores[1],
                            )
                        )
                    for mode, channels in [
                        ("anchor", ()),
                        ("id", (0, 1)),
                        ("origin", select(reports)),
                        ("audit", select(reports, scores)),
                    ]:
                        key = tuple(names[i] for i in channels)
                        if key not in cache:
                            evidence = [anchor] + [blocks[k] for k in key]
                            candidate = predict(p, policy, evidence)
                            support = sum(
                                (m.gather(1, candidate[:, None]).flatten() > 0).long()
                                for m in evidence
                            )
                            cache[key] = torch.where(support >= 2, candidate, first)
                        out = cache[key]
                        hit = out == y
                        counts = (
                            torch.stack(
                                [
                                    known,
                                    known & hit,
                                    known & (first != out),
                                    known & ~before & hit,
                                    known & before & ~hit,
                                ],
                                1,
                            )
                            .reshape(-1, 64, 5)
                            .sum(1)
                        )
                        for i, (n, h, c, f, l) in enumerate(counts.tolist()):
                            rows.append(
                                dict(
                                    book=book,
                                    fragment=j * 16 + i,
                                    seed=seed,
                                    case=case,
                                    mode=mode,
                                    known=n,
                                    correct=h,
                                    changes=c,
                                    fixed=f,
                                    broken=l,
                                )
                            )
        print(book, flush=True)
    save(ROOT / "audit.csv", audits)
    save(ROOT / "fragments.csv", rows)


if __name__ == "__main__":
    run()
