"""Independent paired evaluation on S19 books and CPU timing."""

import csv, hashlib, io, time, statistics, sys
import numpy as np
from scale import ROOT, RUN, GRU, F, torch, save, books, corpus

WIDTHS = (196, 1000)


def pack():
    out = ROOT / "weights"
    out.mkdir()
    lines = []
    for width in WIDTHS:
        name = f"gru-{width}.pt"
        raw = (RUN / name).read_bytes()
        lines.append(f"{hashlib.sha256(raw).hexdigest()}  {name}\n")
        for i in range(0, len(raw), 524288):
            (out / f"{name}.{i // 524288:03d}").write_bytes(raw[i : i + 524288])
    (ROOT / "weights.sha256").write_text("".join(lines), encoding="utf-8")


def load(width):
    name = f"gru-{width}.pt"
    raw = b"".join(p.read_bytes() for p in sorted((ROOT / "weights").glob(name + ".*")))
    if (
        f"{hashlib.sha256(raw).hexdigest()}  {name}"
        not in (ROOT / "weights.sha256").read_text(encoding="utf-8").splitlines()
    ):
        raise ValueError(name)
    m = GRU(width=width)
    m.load_state_dict(torch.load(io.BytesIO(raw), weights_only=True))
    return m.eval()


def metrics(a):
    known, correct, han, hits, bits = a.T
    return np.array([100 * correct / known, 100 * hits / han, bits / known])


def summary(groups):
    rng = np.random.default_rng(27)
    pairs = {}
    for book, models in groups.items():
        draws = rng.integers(128, size=(10000, 128))
        pairs[book] = np.stack(
            [
                np.vstack((a.sum(0), a[draws].sum(1)))
                for a in (models[w] for w in WIDTHS)
            ]
        )
    pairs["pooled"] = sum(pairs.values())
    for book, (small, big) in pairs.items():
        for key, x, y in zip(
            ("known_pct", "han_pct", "bpc"), metrics(small), metrics(big)
        ):
            lo, hi = np.quantile(y[1:] - x[1:], [0.025, 0.975])
            yield dict(
                book=book,
                metric=key,
                small=round(x[0], 6),
                large=round(y[0], 6),
                delta=round(y[0] - x[0], 6),
                low=round(lo, 6),
                high=round(hi, 6),
            )


@torch.inference_mode()
def evaluate():
    torch.set_num_threads(1)
    _, vocab = corpus()
    ids = {c: i for i, c in enumerate(vocab)}
    ishan = torch.tensor([len(c) == 1 and "一" <= c <= "鿿" for c in vocab])
    data = {
        k: torch.tensor(
            [
                [ids.get(c, 0) for c in doc[i : i + 65]]
                for i in (len(doc) * j // 129 for j in range(1, 129))
            ]
        )
        for k, doc in books("s19")
    }
    groups = {k: {} for k in data}
    fragments = []
    models = {w: load(w) for w in WIDTHS}
    for w, m in models.items():
        for k, batch in data.items():
            values = []
            for b in batch.split(16):
                y = b[:, 1:]
                logits = m(b[:, :-1])
                known = y != 0
                hit = logits.argmax(-1) == y
                han = ishan[y]
                bits = F.cross_entropy(
                    logits.transpose(1, 2), y, reduction="none", ignore_index=0
                ).double() / np.log(2)
                values.extend(
                    zip(
                        *(
                            a.sum(1).tolist()
                            for a in (known, known & hit, han, han & hit, bits)
                        )
                    )
                )
            groups[k][w] = np.array(values)
            for j, (n, c, h, t, l) in enumerate(values):
                fragments.append(
                    dict(
                        width=w,
                        book=k,
                        fragment=j,
                        known=n,
                        correct=c,
                        han=h,
                        hits=t,
                        bits=round(l, 9),
                    )
                )
    save(ROOT / "fragments.csv", fragments)
    rows = list(summary(groups))
    save(ROOT / "summary.csv", rows)
    print(rows[-3:], flush=True)
    if "time" not in sys.argv:
        return
    times = {w: [] for w in WIDTHS}
    batches = torch.cat(list(data.values()))[:, :-1].split(16)
    for i in range(4):
        for w in WIDTHS[:: (-1) ** i]:
            start = time.perf_counter()
            for x in batches:
                models[w](x)
            times[w].append(time.perf_counter() - start)
    stats = []
    for w, m in models.items():
        with (ROOT / f"train-{w}.csv").open(encoding="utf-8") as f:
            last = list(csv.DictReader(f))[-1]
        stats.append(
            dict(
                width=w,
                parameters=sum(p.numel() for p in m.parameters()),
                train_s=last["seconds"],
                peak_kib=last["peak_kib"],
                inference_s=statistics.median(times[w]),
                **{f"run{i}": t for i, t in enumerate(times[w], 1)},
            )
        )
    save(ROOT / "cost.csv", stats)


if __name__ == "__main__":
    if "pack" in sys.argv:
        pack()
    evaluate()
