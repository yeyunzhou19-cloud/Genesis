"""Evaluate frozen checkpoints and isolate the effect of persistent extra updates."""

import csv
import hashlib
import io
import sys
import time
from statistics import median
import numpy as np
from genesis.memory import Memory, blend, keys
from genesis.policies import GainGate, examples, route
from scale import ROOT, RUN, corpus, books, GRU, torch, save

NAME = "gru-1000.pt"


def pack():
    raw = (RUN / NAME).read_bytes()
    folder = ROOT / "weights"
    folder.mkdir()
    for i in range(0, len(raw), 524288):
        (folder / f"{NAME}.{i // 524288:03d}").write_bytes(raw[i : i + 524288])
    (ROOT / "weights.sha256").write_text(
        f"{hashlib.sha256(raw).hexdigest()}  {NAME}\n", encoding="utf-8"
    )


def load(source):
    folder, name, width = {
        "small": (ROOT.parent / "s20", "gru-once-100625.pt", 196),
        "early": (ROOT.parent / "s27", NAME, 1000),
        "full": (ROOT, NAME, 1000),
    }[source]
    raw = b"".join(
        p.read_bytes() for p in sorted((folder / "weights").glob(name + ".*"))
    )
    if (
        f"{hashlib.sha256(raw).hexdigest()}  {name}"
        not in (folder / "weights.sha256").read_text(encoding="utf-8").splitlines()
    ):
        raise ValueError(name)
    model = GRU(width=width)
    model.load_state_dict(torch.load(io.BytesIO(raw), weights_only=True))
    return model.eval()


def fit_gate(model, docs, encode):
    samples = torch.stack(
        [
            encode(doc[i : i + 65])
            for doc in docs.values()
            for i in (len(doc) * j // 33 for j in range(1, 33))
        ]
    )
    h, y = zip(*(examples(model, b[:, :-1], b[:, 1:]) for b in samples.split(16)))
    h = torch.cat(h).double()
    x = torch.cat((h, torch.ones(len(h), 1)), 1)
    w = torch.linalg.solve(x.T @ x + torch.eye(x.size(1)), x.T @ torch.cat(y).double())
    gate = GainGate(h.size(1))
    gate.score.weight.copy_(w[:-1])
    gate.score.bias.copy_(w[-1])
    return gate, (x @ w).median().item()


def predict(model, x, policy, gate, threshold):
    if policy == "one":
        return model(x)
    if policy == "gate":
        logits, ticks = route(model, x, gate, 32, threshold)
        assert (ticks.sum(1) == 96).all()
        return logits
    if policy == "alt":
        return model(x, torch.tensor([1, 2]).repeat(len(x), 32))
    raise ValueError(policy)


def memory(tokens):
    mem = Memory(4096)
    for i in range(2, 16384):
        p = tokens[max(0, i - 5) : i]
        if tokens[i] and any(keys(p)):
            mem.write(p, tokens[i])
        if mem.version == 8192:
            break
    assert mem.version == 8192
    return Memory.restore(mem.dump())


def metrics(a):
    n, c, h, t, b = a.T
    return np.array([100 * c / n, 100 * t / h, b / n])


def summarize(groups, split, left, right):
    rng = np.random.default_rng(28)
    results = {}
    for k, group in groups.items():
        ix = rng.integers(128, size=(10000, 128))
        results[k] = np.stack(
            [np.vstack([a.sum(0), a[ix].sum(1)]) for a in (group[left], group[right])]
        )
    results["pooled"] = sum(results.values())
    for book, (a, b) in results.items():
        for metric, x, y in zip(
            ("known_pct", "han_pct", "bpc"), metrics(a), metrics(b)
        ):
            lo, hi = np.quantile(x[1:] - y[1:], [0.025, 0.975])
            yield dict(
                split=split,
                book=book,
                left=left,
                right=right,
                metric=metric,
                delta=round(x[0] - y[0], 6),
                low=round(lo, 6),
                high=round(hi, 6),
            )


@torch.inference_mode()
def evaluate():
    torch.set_num_threads(2)
    torch.manual_seed(42)
    docs, vocab = corpus()
    ids = {c: i for i, c in enumerate(vocab)}
    han = torch.tensor([len(c) == 1 and "一" <= c <= "鿿" for c in vocab])

    def encode(text):
        return torch.tensor([ids.get(c, 0) for c in text])

    test = dict(books("s19"))
    models = {key: load(key) for key in ("small", "early", "full")}
    gate, threshold = fit_gate(models["full"], docs, encode)
    summary, fragments, paired = [], [], []
    for split in ("s19", "s26"):
        groups = {}
        for book, doc in test.items():
            if split == "s19":
                batch = torch.stack(
                    [
                        encode(doc[i : i + 65])
                        for i in (len(doc) * j // 129 for j in range(1, 129))
                    ]
                )
                modes = {"small": "one", "early": "one", "full": "one"}
            else:
                tokens = encode(doc).tolist()
                mem = memory(tokens)
                batch = torch.tensor(tokens[16384 : 16384 + 128 * 65]).reshape(128, 65)
                modes = {"full": "one", "alt": "alt", "gate": "gate"}
            groups[book] = {}
            for name, policy in modes.items():
                model = models.get(name, models["full"])
                values = {name: []}
                if split == "s26":
                    values[name + "_mem"] = []
                for b in batch.split(16):
                    x, y = b[:, :-1], b[:, 1:]
                    logits = predict(model, x, policy, gate, threshold)
                    for label, rows in values.items():
                        p = (
                            blend(logits, x, mem)
                            if label.endswith("_mem")
                            else logits.softmax(-1)
                        )
                        hit = p.argmax(-1) == y
                        valid = y != 0
                        bits = -p.gather(2, y[..., None]).squeeze(-1).double().log2()
                        assert torch.isfinite(bits).all()
                        rows.extend(
                            zip(
                                *(
                                    v.sum(1).tolist()
                                    for v in (
                                        valid,
                                        hit & valid,
                                        han[y],
                                        hit & han[y],
                                        bits * valid,
                                    )
                                )
                            )
                        )
                for label, rows in values.items():
                    groups[book][label] = np.array(rows)
                    for j, (n, c, h, t, bits) in enumerate(rows):
                        fragments.append(
                            dict(
                                split=split,
                                book=book,
                                mode=label,
                                fragment=j,
                                known=n,
                                correct=c,
                                han=h,
                                hits=t,
                                bits=round(bits, 9),
                            )
                        )
                print(split, book, name, flush=True)
        for mode in next(iter(groups.values())):
            total = sum(g[mode].sum(0) for g in groups.values())
            acc, h, b = metrics(total)
            summary.append(
                dict(
                    split=split,
                    mode=mode,
                    han=int(total[2]),
                    hits=int(total[3]),
                    known_pct=round(acc, 6),
                    han_pct=round(h, 6),
                    bpc=round(b, 6),
                )
            )
        pairs = (
            [("full", "small"), ("full", "early")]
            if split == "s19"
            else [
                ("full_mem", "full"),
                ("gate", "alt"),
                ("gate_mem", "alt_mem"),
                ("gate", "full"),
                ("gate_mem", "gate"),
            ]
        )
        for left, right in pairs:
            paired.extend(summarize(groups, split, left, right))
    save(ROOT / "summary.csv", summary)
    save(ROOT / "paired.csv", paired)
    save(ROOT / "fragments.csv", fragments)


if __name__ == "__main__":
    if "pack" in sys.argv:
        pack()
    evaluate()
