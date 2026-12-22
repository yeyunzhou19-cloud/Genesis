"""Compare frozen CTM with the archived S28 GRU on identical S19 targets."""

import argparse
import csv
import hashlib
import io

import numpy as np
import torch

from experiments.s28.scale import books, corpus
from experiments.s40.train import ROOT, RUN, WIDTH
from genesis.evaluation import save
from genesis.models import CTM, GRU


def load(name, step, folder=ROOT / "weights"):
    if name == "ctm":
        model = CTM(width=WIDTH)
        raw = (folder / f"ctm-{step}.pt").read_bytes()
    else:
        folder = ROOT.parent / ("s27" if step == 250 else "s28")
        raw = b"".join(
            p.read_bytes() for p in sorted((folder / "weights").glob("gru-1000.pt.*"))
        )
        assert (
            f"{hashlib.sha256(raw).hexdigest()}  gru-1000.pt"
            in (folder / "weights.sha256").read_text(encoding="utf-8").splitlines()
        )
        model = GRU(width=1000)
    model.load_state_dict(torch.load(io.BytesIO(raw), weights_only=True))
    return model.eval()


def scores(model, batch, han):
    result = []
    for b in batch.split(16):
        y = b[:, 1:]
        p = model(b[:, :-1]).softmax(-1)
        hit = p.argmax(-1) == y
        valid = y != 0
        bits = -p.gather(2, y[..., None]).squeeze(-1).double().log2()
        assert torch.isfinite(bits).all()
        result.extend(
            torch.stack(
                [
                    v.sum(1)
                    for v in (valid, hit & valid, han[y], hit & han[y], bits * valid)
                ],
                1,
            ).tolist()
        )
    return np.asarray(result)


def metrics(a):
    known, correct, han, hits, bits = a.T
    return {
        "known_pct": 100 * correct / known,
        "han_pct": 100 * hits / han,
        "bpc": bits / known,
    }


def paired(left, right):
    assert left.keys() == right.keys()
    rng = np.random.default_rng(28)
    groups = {}
    for book, a in left.items():
        b = right[book]
        assert a.shape == b.shape == (128, 5)
        np.testing.assert_array_equal(a[:, [0, 2]], b[:, [0, 2]])
        ix = rng.integers(128, size=(10000, 128))
        groups[book] = np.stack([np.vstack([v.sum(0), v[ix].sum(1)]) for v in (a, b)])
    groups["pooled"] = sum(groups.values())
    for book, (a, b) in groups.items():
        x, y = metrics(a), metrics(b)
        for key in x:
            d = x[key] - y[key]
            low, high = np.quantile(d[1:], [0.025, 0.975])
            yield {
                "book": book,
                "metric": key,
                "delta": round(d[0], 6),
                "low": round(low, 6),
                "high": round(high, 6),
            }


@torch.inference_mode()
def evaluate(step, folder=ROOT / "weights"):
    torch.set_num_threads(2)
    _, vocab = corpus()
    ids = {c: i for i, c in enumerate(vocab)}
    han = torch.tensor([len(c) == 1 and "一" <= c <= "鿿" for c in vocab])
    samples = {}
    for book, doc in books("s19"):
        samples[book] = torch.tensor(
            [
                [ids.get(c, 0) for c in doc[i : i + 65]]
                for i in (len(doc) * j // 129 for j in range(1, 129))
            ]
        )
    with (ROOT.parent / "s28/fragments.csv").open(encoding="utf-8") as f:
        ref = {
            (int(r["book"]), int(r["fragment"])): [
                float(r[k]) for k in ("known", "correct", "han", "hits", "bits")
            ]
            for r in csv.DictReader(f)
            if r["split"] == "s19" and r["mode"] == ("early" if step == 250 else "full")
        }
    groups = {}
    rows = []
    summary = []
    for name in ("gru", "ctm"):
        model = load(name, step, folder)
        groups[name] = {}
        for book, batch in samples.items():
            a = scores(model, batch, han)
            groups[name][book] = a
            for i, (n, c, h, t, b) in enumerate(a):
                if name == "gru":
                    np.testing.assert_allclose(a[i], ref[book, i], atol=0.001, rtol=0)
                rows.append(
                    {
                        "model": name,
                        "book": book,
                        "fragment": i,
                        "known": int(n),
                        "correct": int(c),
                        "han": int(h),
                        "hits": int(t),
                        "bits": round(b, 9),
                    }
                )
        pooled = np.vstack(list(groups[name].values()))
        for book, a in [*groups[name].items(), ("pooled", pooled)]:
            total = a.sum(0)
            summary.append(
                {
                    "model": name,
                    "step": step,
                    "book": book,
                    "han": int(total[2]),
                    "hits": int(total[3]),
                    **{k: round(v, 6) for k, v in metrics(total).items()},
                }
            )
        assert summary[-1]["han"] == 12955
        print(summary[-1], flush=True)
    save(ROOT / f"fragments-{step}.csv", rows)
    save(ROOT / f"summary-{step}.csv", summary)
    save(ROOT / f"paired-{step}.csv", list(paired(groups["ctm"], groups["gru"])))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("step", type=int, choices=(250, 1258))
    parser.add_argument("--local", action="store_true")
    args = parser.parse_args()
    evaluate(args.step, RUN if args.local else ROOT / "weights")
