"""S38: fresh edits with randomized distractor ranks."""

from collections import Counter
from pathlib import Path

import torch

from benchmarks.replay import EXP, books, model
from experiments.s31.study import SEEDS, feedback, prepare
from genesis.context_gate import encode
from genesis.matched import redirect
from genesis.revision import decide, network, propose

ROOT = Path(__file__).resolve().parent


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
    rows = []
    state = []
    net.head[0].register_forward_hook(
        lambda module, args, out: state.append(out.flatten(0, 1))
    )
    torch.manual_seed(38)
    for book, doc in [*books(EXP / "s19"), (23950, docs[23950]), (25327, docs[25327])]:
        for start in (512, 640, 768):
            mem, batch = prepare(doc[:16384] + doc[16384 + start * 65 :], ids)
            collect(net, state, policies, mem, batch, book, start, rows)
            print(book, start, flush=True)
    torch.save(rows, ROOT / "edits.pt")


def collect(net, state, policies, mem, batch, book, start, rows):
    for j, b in enumerate(batch.split(16)):
        x, y = b[:, :-1], b[:, 1:].flatten()
        p = net(x, torch.tensor([1, 2]).repeat(len(x), 32)).flatten(0, 1).softmax(-1)
        hidden = state.pop()
        anchor, B, C = [feedback(m, x, p) for m in mem]
        rank = (torch.rand(len(p), 1) * 15).long() + 1
        dest = p.topk(16, 1).indices.gather(1, rank)
        cases = [("clean", B, C), ("noise", redirect(B, dest), redirect(C, dest))]
        known = y != 0
        firsts = {
            seed: predict(p, policy, [anchor]) for seed, policy in policies.items()
        }
        for case, left, right in cases:
            for seed, policy in policies.items():
                first = firsts[seed]
                evidence = [anchor, left, right]
                candidate = predict(p, policy, evidence)
                support = sum(
                    (m.gather(1, candidate[:, None]).flatten() > 0).long()
                    for m in evidence
                )
                raw = torch.where(support >= 2, candidate, first)
                take = known & (raw != first)
                z = encode(p, hidden, evidence, first, raw)
                gain = (raw == y).float() - (first == y).float()
                pos = (start + j * 16) * 64 + torch.arange(len(p))
                rows.append((book, case, seed, pos[take], z[take], gain[take]))


if __name__ == "__main__":
    run()
