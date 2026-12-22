"""Exploratory: permit skipping the entire extra budget."""

import torch

from experiments.s41.study import ROOT, books, corpus, load
from genesis.evaluation import save
from genesis.policies import GainGate


def optional(model, x, gate, cap=32):
    state = model.initial(len(x))
    left = x.new_full((len(x),), cap)
    outputs = []
    actions = []
    for token in model.emb(x).unbind(1):
        h, state = model.step(token, state)
        take = (gate(h) > 0) & (left > 0)
        idx = take.nonzero().flatten()
        if len(idx):
            extra, updated = model.step(
                torch.zeros_like(token[idx]), tuple(v[idx] for v in state)
            )
            h = h.index_copy(0, idx, extra)
            state = tuple(
                v.index_copy(0, idx, u) for v, u in zip(state, updated, strict=True)
            )
        left -= take.long()
        actions.append(take.long() + 1)
        outputs.append(h)
    return model.head(torch.stack(outputs, 1)), torch.stack(actions, 1)


@torch.inference_mode()
def run():
    torch.set_num_threads(2)
    model = load("ctm", 1258)
    gate = GainGate(1276)
    gate.load_state_dict(torch.load(ROOT / "gate.pt", weights_only=True)["gate"])
    _, vocab = corpus()
    ids = {c: i for i, c in enumerate(vocab)}
    han = torch.tensor([len(c) == 1 and "一" <= c <= "鿿" for c in vocab])
    rows = []
    for book, doc in books("s19"):
        batch = torch.tensor(
            [
                [ids.get(c, 0) for c in doc[i : i + 65]]
                for i in (len(doc) * j // 129 for j in range(1, 129))
            ]
        )
        for j, b in enumerate(batch.split(16)):
            x, y = b[:, :-1], b[:, 1:]
            z, t = optional(model, x, gate)
            assert (t.sum(1) <= 96).all()
            valid = y != 0
            hit = z.argmax(-1) == y
            bits = -z.softmax(-1).gather(2, y[..., None]).squeeze(-1).double().log2()
            assert torch.isfinite(bits).all()
            for i in range(len(b)):
                rows.append(
                    {
                        "book": book,
                        "fragment": 16 * j + i,
                        "mode": "optional",
                        "ticks": "".join(map(str, t[i].tolist())),
                        "known": int(valid[i].sum()),
                        "correct": int((hit[i] & valid[i]).sum()),
                        "han": int(han[y[i]].sum()),
                        "hits": int((hit[i] & han[y[i]]).sum()),
                        "bits": round(float((bits[i] * valid[i]).sum()), 9),
                    }
                )
    save(ROOT / "optional.csv", rows)


if __name__ == "__main__":
    run()
