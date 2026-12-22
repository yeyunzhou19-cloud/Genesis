"""Evaluate frozen checkpoints and isolate the effect of persistent extra updates."""

import csv
import hashlib
import io
import sys
import numpy as np
from genesis.memory import Memory, blend, keys
from genesis.policies import GainGate, examples, route
from experiments.s28.scale import corpus, books, GRU, torch, save
from .train import ROOT, RUN, EARLY, FULL


def pack():
    folder = ROOT / "weights"
    folder.mkdir()
    hashes = []
    for n in (EARLY, FULL):
        name = f"gru-{n}.pt"
        raw = (RUN / name).read_bytes()
        hashes.append(f"{hashlib.sha256(raw).hexdigest()}  {name}\n")
        for i in range(0, len(raw), 524288):
            (folder / f"{name}.{i // 524288:03d}").write_bytes(raw[i : i + 524288])
    (ROOT / "weights.sha256").write_text("".join(hashes), encoding="utf-8")


def load(n):
    folder, name, width = ROOT, f"gru-{n}.pt", 1000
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


def previous(split, book):
    rows = {}
    with (ROOT.parent / "s28/fragments.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["split"] == split and int(r["book"]) == book:
                group = rows.setdefault("s28_" + r["mode"], [])
                assert len(group) == int(r["fragment"])
                group.append(
                    [float(r[k]) for k in ("known", "correct", "han", "hits", "bits")]
                )
    return {k: np.array(v) for k, v in rows.items()}


def measure(model, batch, mode, gate, threshold, book):
    g = torch.Generator().manual_seed(240000 + book)
    random = (
        1
        + (torch.rand((len(batch), 64), generator=g).argsort(1).argsort(1) < 32).long()
    )
    for j, b in enumerate(batch.split(16)):
        x, y = b[:, :-1], b[:, 1:]
        if mode == "random":
            logits = model(x, random[j * 16 : j * 16 + 16])
        elif mode == "two":
            logits = model(x, torch.full_like(x, 2))
        else:
            logits = predict(model, x, mode, gate, threshold)
        yield logits, x, y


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
    early, model = load(EARLY), load(FULL)
    gate, threshold = fit_gate(model, docs, encode)
    fragments, pooled, paired = [], [], []
    for split in ("s19", "s26"):
        groups = {}
        for book, doc in test.items():
            group = groups[book] = previous(split, book)
            if split == "s19":
                batch = torch.stack(
                    [
                        encode(doc[i : i + 65])
                        for i in (len(doc) * j // 129 for j in range(1, 129))
                    ]
                )
                mem = None
                modes = ["early", "one", "two", "alt", "random", "gate"]
            else:
                tokens = encode(doc).tolist()
                batch = torch.tensor(tokens[16384 : 16384 + 128 * 65]).reshape(128, 65)
                mem = memory(tokens)
                modes = ["one", "alt", "random", "gate"]
            for mode in modes:
                net, rule = (early, "one") if mode == "early" else (model, mode)
                scores = {mode: []}
                if mem:
                    scores[mode + "_mem"] = []
                for logits, x, y in measure(net, batch, rule, gate, threshold, book):
                    for name, values in scores.items():
                        probs = (
                            blend(logits, x, mem)
                            if name.endswith("_mem")
                            else logits.softmax(-1)
                        )
                        hits = probs.argmax(-1) == y
                        valid = y != 0
                        bits = (
                            -probs.gather(2, y[..., None]).squeeze(-1).double().log2()
                        )
                        assert torch.isfinite(bits).all()
                        values.extend(
                            zip(
                                *(
                                    a.sum(1).tolist()
                                    for a in (
                                        valid,
                                        hits & valid,
                                        han[y],
                                        hits & han[y],
                                        bits * valid,
                                    )
                                )
                            )
                        )
                for name, values in scores.items():
                    group[name] = np.array(values)
                    np.testing.assert_array_equal(
                        group[name][:, [0, 2]], group["s28_full"][:, [0, 2]]
                    )
                    for j, (n, c, h, t, bits) in enumerate(values):
                        fragments.append(
                            dict(
                                split=split,
                                book=book,
                                mode=name,
                                fragment=j,
                                known=n,
                                correct=c,
                                han=h,
                                hits=t,
                                bits=round(bits, 9),
                            )
                        )
                print(split, book, mode, flush=True)
        for mode in next(iter(groups.values())):
            total = sum(g[mode].sum(0) for g in groups.values())
            acc, h, b = metrics(total)
            pooled.append(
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
        pairs = [
            ("one", "s28_full"),
            ("alt", "one"),
            ("gate", "random"),
            ("gate", "alt"),
            ("gate", "s28_full"),
        ]
        if split == "s19":
            pairs.extend([("early", "s28_early"), ("two", "one")])
        else:
            pairs.extend(
                [
                    ("alt", "s28_alt"),
                    ("gate", "s28_gate"),
                    ("gate_mem", "s28_gate_mem"),
                    ("gate_mem", "s28_full_mem"),
                    ("gate_mem", "alt_mem"),
                    ("gate_mem", "gate"),
                    ("one_mem", "one"),
                ]
            )
        for left, right in pairs:
            paired.extend(summarize(groups, split, left, right))
    save(ROOT / "summary.csv", pooled)
    save(ROOT / "fragments.csv", fragments)
    save(ROOT / "paired.csv", paired)


if __name__ == "__main__":
    if "pack" in sys.argv:
        pack()
    evaluate()
