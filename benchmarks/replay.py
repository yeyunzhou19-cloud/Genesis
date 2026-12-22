"""Standalone S24 GRU and CTM replay and hidden-state gate pilot."""

import argparse
import csv
import hashlib
import io
import statistics
import time
from collections import Counter
from pathlib import Path

import torch

from genesis.evaluation import save
from genesis.models import CTM, GRU
from genesis.policies import GainGate, examples, route

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "experiments"


def books(folder):
    for line in (folder / "sources.sha256").read_text(encoding="utf-8").splitlines():
        digest, name = line.split()
        raw = (folder / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(name)
        text = raw.decode("utf-8-sig")
        yield (
            int(Path(name).stem),
            "".join(
                text[
                    text.index("第一回") : text.index("*** END OF THE PROJECT")
                ].split()
            ),
        )


def model(kind="gru"):
    folder = EXP / "s24"
    name = f"{kind}-6439616.pt"
    raw = b"".join(
        p.read_bytes() for p in sorted((folder / "weights").glob(name + ".*"))
    )
    digest = hashlib.sha256(raw).hexdigest()
    if (
        f"{digest}  {name}"
        not in (folder / "weights.sha256").read_text(encoding="utf-8").splitlines()
    ):
        raise ValueError(name)
    m = CTM() if kind == "ctm" else GRU()
    m.load_state_dict(torch.load(io.BytesIO(raw), weights_only=True))
    return m.eval()


def retention(kind, m, gate, threshold, encode, han, out):
    from genesis.memory import Memory, keys, blend

    with (EXP / "s26/pooled.csv").open(encoding="utf-8") as f:
        ref = {r["mode"]: r for r in csv.DictReader(f) if r["kind"] == kind}
    totals = Counter()
    for _, doc in books(EXP / "s19"):
        tokens = encode(doc).tolist()
        mem = Memory(4096)
        for i in range(2, 16384):
            prefix = tokens[max(0, i - 5) : i]
            if tokens[i] and any(keys(prefix)):
                mem.write(prefix, tokens[i])
            if mem.version == 8192:
                break
        assert mem.version == 8192
        mem = Memory.restore(mem.dump())
        for b in (
            torch.tensor(tokens[16384 : 16384 + 128 * 65]).reshape(128, 65).split(16)
        ):
            x, y = b[:, :-1], b[:, 1:]
            for policy, p in (
                ("alt12", m(x, torch.tensor([1, 2]).repeat(len(x), 32))),
                ("gate", route(m, x, gate, 32, threshold)[0]),
            ):
                for mode, q in (("off", p.softmax(-1)), ("split", blend(p, x, mem))):
                    totals[policy, mode] += int(((q.argmax(-1) == y) & han[y]).sum())
            totals["han"] += int(han[y].sum())
    rows = []
    for policy in ("alt12", "gate"):
        for mode in ("off", "split"):
            hits = totals[policy, mode]
            if policy == "alt12":
                assert hits == int(ref[mode]["hits"])
            rows.append(
                dict(
                    policy=policy,
                    mode=mode,
                    hits=hits,
                    han=totals["han"],
                    pct=100 * hits / totals["han"],
                )
            )
    save(out / "memory.csv", rows)


@torch.no_grad()
def main():
    torch.set_num_threads(1)
    torch.manual_seed(42)
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=["gru", "ctm"], default="gru")
    kind = parser.parse_args().model
    out = ROOT / "runs" / kind
    m = model(kind)
    train = [doc for k, doc in books(EXP / "s18") if k not in (23950, 25327, 24032)]
    vocab = ["<unk>"] + [c for c, n in Counter("".join(train)).most_common(1999)]
    ids = {c: i for i, c in enumerate(vocab)}
    han = torch.tensor([len(c) == 1 and "一" <= c <= "鿿" for c in vocab])

    def encode(text):
        return torch.tensor([ids.get(c, 0) for c in text])

    test = torch.stack(
        [
            encode(doc[i : i + 65])
            for _, doc in books(EXP / "s19")
            for i in (len(doc) * j // 129 for j in range(1, 129))
        ]
    )
    batches = test.split(16)
    gate = GainGate(m.emb.embedding_dim)
    # Ridge regression on a fixed sample of training windows only.
    samples = torch.stack(
        [
            encode(doc[i : i + 65])
            for doc in train
            for i in (len(doc) * j // 33 for j in range(1, 33))
        ]
    )
    h, y = zip(*(examples(m, b[:, :-1], b[:, 1:]) for b in samples.split(16)))
    x = torch.cat(h).double()
    x = torch.cat((x, torch.ones(len(x), 1)), 1)
    w = torch.linalg.solve(x.T @ x + torch.eye(x.size(1)), x.T @ torch.cat(y).double())
    gate.score.weight.copy_(w[:-1])
    gate.score.bias.copy_(w[-1])
    threshold = (x @ w).median().item()
    fixed = {
        "one": torch.ones(256, 64, dtype=torch.long),
        "two": torch.full((256, 64), 2),
        "alt12": torch.tensor([1, 2]).repeat(256, 32),
        "alt21": torch.tensor([2, 1]).repeat(256, 32),
    }
    for seed in (42, 43, 44):
        fixed[f"random{seed}"] = (
            1
            + (
                torch.rand(
                    256, 64, generator=torch.Generator().manual_seed(seed)
                ).argsort(1)
                < 32
            ).long()
        )
    modes = [*fixed, "gate"]

    def predict(mode, i):
        x = batches[i][:, :-1]
        if mode == "gate":
            return route(m, x, gate, 32, threshold)
        ticks = fixed[mode][i * 16 : i * 16 + 16]
        return m(x, ticks), ticks

    with (EXP / "s24/pooled.csv").open(encoding="utf-8") as f:
        ref = {
            r["mode"]: r
            for r in csv.DictReader(f)
            if r["source"] == "s24" and r["targets"] == "6439616" and r["kind"] == kind
        }
    results = []
    for mode in modes:
        hits = known = 0
        bits = 0.0
        for i, b in enumerate(batches):
            p, t = predict(mode, i)
            if mode == "gate":
                assert (t.sum(1) == 96).all()
                torch.testing.assert_close(p, m(b[:, :-1], t), atol=1e-4, rtol=1e-4)
            target = b[:, 1:]
            hits += int(((p.argmax(-1) == target) & han[target]).sum())
            known += int((target != 0).sum())
            bits -= (
                p.log_softmax(-1)
                .gather(-1, target.unsqueeze(-1))
                .squeeze(-1)[target != 0]
                .double()
                .sum()
                .item()
                / 0.6931471805599453
            )
        if mode in ref:
            assert (
                hits == int(ref[mode]["hits"])
                and abs(bits / known - float(ref[mode]["bpc"])) < 1e-5
            )
        results.append(
            dict(
                mode=mode,
                hits=hits,
                han_pct=round(100 * hits / int(han[test[:, 1:]].sum()), 5),
                bpc=round(bits / known, 6),
            )
        )
    save(out / "replay.csv", results)
    print(results, flush=True)
    retention(kind, m, gate, threshold, encode, han, out)
    times = {mode: [] for mode in modes}
    for j in range(3):
        for mode in modes[j:] + modes[:j]:
            start = time.perf_counter()
            for i in range(len(batches)):
                predict(mode, i)
            times[mode].append(time.perf_counter() - start)
    save(
        out / "timing.csv",
        [
            dict(mode=k, median=statistics.median(v), r1=v[0], r2=v[1], r3=v[2])
            for k, v in times.items()
        ],
    )


if __name__ == "__main__":
    main()
