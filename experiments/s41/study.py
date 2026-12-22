"""S41: equal-budget routing and state carry-over on frozen S40."""

from pathlib import Path

import torch

from experiments.s28.scale import books, corpus
from experiments.s29.evaluate import fit_gate
from experiments.s40.evaluate import load
from genesis.evaluation import save
from genesis.policies import route

ROOT = Path(__file__).resolve().parent
MODES = (
    "one",
    "two",
    "alt12",
    "alt21",
    "random41",
    "random42",
    "random43",
    "gate",
    "branch",
)


def schedule(mode, book):
    if mode.startswith("random"):
        g = torch.Generator().manual_seed(book * 100 + int(mode[6:]))
        return 1 + (torch.rand(128, 64, generator=g).argsort(1) < 32).long()
    a, b = {"one": (1, 1), "two": (2, 2), "alt12": (1, 2), "alt21": (2, 1)}[mode]
    return torch.tensor([a, b]).repeat(128, 32)


def branch(model, x, ticks):
    """Use selected extra steps for readout only, retaining single-step history."""
    state = model.initial(len(x))
    outputs = []
    for token, t in zip(model.emb(x).unbind(1), ticks.unbind(1), strict=True):
        h, state = model.step(token, state)
        i = (t == 2).nonzero().flatten()
        if len(i):
            extra, _ = model.step(
                torch.zeros_like(token[i]), tuple(v[i] for v in state)
            )
            h = h.index_copy(0, i, extra)
        outputs.append(h)
    return model.head(torch.stack(outputs, 1))


@torch.inference_mode()
def run():
    torch.set_num_threads(2)
    torch.manual_seed(41)
    model = load("ctm", 1258)
    docs, vocab = corpus()
    ids = {c: i for i, c in enumerate(vocab)}
    han = torch.tensor([len(c) == 1 and "一" <= c <= "鿿" for c in vocab])

    def encode(doc):
        return torch.tensor([ids.get(c, 0) for c in doc])

    gate, threshold = fit_gate(model, docs, encode)
    torch.save({"gate": gate.state_dict(), "threshold": threshold}, ROOT / "gate.pt")
    print("threshold", threshold, flush=True)
    rows = []
    for book, doc in books("s19"):
        batch = torch.stack(
            [
                encode(doc[i : i + 65])
                for i in (len(doc) * j // 129 for j in range(1, 129))
            ]
        )
        fixed = {m: schedule(m, book) for m in MODES[:-2]}
        for j, b in enumerate(batch.split(16)):
            x, y = b[:, :-1], b[:, 1:]
            routed, ticks = route(model, x, gate, 32, threshold)
            if j == 0:
                torch.testing.assert_close(
                    routed, model(x, ticks), atol=0.001, rtol=0.001
                )
            for mode in MODES:
                if mode == "gate":
                    z, t = routed, ticks
                elif mode == "branch":
                    z, t = branch(model, x, ticks), ticks
                else:
                    t = fixed[mode][16 * j : 16 * j + 16]
                    z = model(x, None if mode == "one" else t)
                budget = {"one": 64, "two": 128}.get(mode, 96)
                assert (t.sum(1) == budget).all()
                valid = y != 0
                hit = z.argmax(-1) == y
                bits = (
                    -z.softmax(-1).gather(2, y[..., None]).squeeze(-1).double().log2()
                )
                assert torch.isfinite(bits).all()
                for i in range(len(b)):
                    rows.append(
                        {
                            "book": book,
                            "fragment": 16 * j + i,
                            "mode": mode,
                            "ticks": "".join(map(str, t[i].tolist())),
                            "known": int(valid[i].sum()),
                            "correct": int((hit[i] & valid[i]).sum()),
                            "han": int(han[y[i]].sum()),
                            "hits": int((hit[i] & han[y[i]]).sum()),
                            "bits": round(float((bits[i] * valid[i]).sum()), 9),
                        }
                    )
            print(book, j, flush=True)
    save(ROOT / "fragments.csv", rows)


if __name__ == "__main__":
    run()
