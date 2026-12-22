"""Evaluate the frozen S28 10M GRU (one step) and the S19 prefix count model.

Per fragment the script stores: targets (64), known targets, correct known
targets, known Han targets, correct known Han targets, bits of known targets,
and unknown targets. Rates:
  known_han_top1 = hits / han            (S28 "已知汉字命中率")
  known_top1     = correct / known       (S28 "已知字符命中率")
  bpc            = bits / known          (S28 BPC over known characters)
  coverage       = known / targets
  unknown_rate   = unknown / targets
  all_han_top1   = hits / all Han targets, counting unknown Han targets as misses
"""

import io
import sys
import time
from collections import Counter, defaultdict

import numpy as np
import torch

from .common import (
    EXP,
    NEW_TEST,
    OLD_TEST,
    ROOT,
    TITLES,
    book_text,
    fragments,
    sha,
    training_docs,
    vocabulary,
    write_csv,
)

sys.path.insert(0, str(EXP / "s28"))
from genesis.models import GRU  # noqa: E402

L = 64
BOOKS = {"old": OLD_TEST, "new": NEW_TEST}


def load_s28():
    folder = EXP / "s28"
    raw = b"".join(p.read_bytes() for p in sorted((folder / "weights").glob("gru-1000.pt.*")))
    import hashlib

    digest = hashlib.sha256(raw).hexdigest()
    if f"{digest}  gru-1000.pt" not in (folder / "weights.sha256").read_text().splitlines():
        raise ValueError("S28 checkpoint hash mismatch")
    model = GRU(width=1000)
    model.load_state_dict(torch.load(io.BytesIO(raw), weights_only=True))
    assert sum(p.numel() for p in model.parameters()) == 10010000
    return model.eval(), digest


def is_han(c):
    return "\u4e00" <= c <= "\u9fff"


@torch.inference_mode()
def gru_rows(model, samples, ids, vocab):
    han = torch.tensor([len(c) == 1 and is_han(c) for c in vocab])
    out = []
    for book, frags in samples.items():
        batch = torch.stack([torch.tensor([ids.get(c, 0) for c in s]) for s in frags])
        rows = []
        for b in batch.split(16):
            x, y = b[:, :-1], b[:, 1:]
            p = model(x).softmax(-1)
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
                            ~valid,
                        )
                    )
                )
            )
        for j, (n, c, h, t, bits, u) in enumerate(rows):
            raw_han = sum(is_han(ch) for ch in frags[j][1:])
            out.append(dict(model="s28_gru10m", book=book, fragment=j, targets=L, known=n,
                            correct=c, han=h, hits=t, bits=round(bits, 9), unknown=u,
                            han_all=raw_han))
    return out


def prefixes(seq, i):
    for size in range(1, min(i, 5) + 1):
        if seq[i - size] == "\0":
            break
        yield seq[i - size:i]


def count_rows(docs, samples, vocab):
    """S19 five-character prefix count model, full traversal of the 11 training books."""
    ids = {c: chr(i) for i, c in enumerate(vocab)}
    enc = lambda doc: "".join(ids.get(c, "\0") for c in doc)
    encoded = {k: [enc(s) for s in v] for k, v in samples.items()}
    wanted = {key for group in encoded.values() for s in group
              for i in range(1, len(s)) for key in prefixes(s, i)}
    table = defaultdict(Counter)
    for doc in docs.values():
        seq_all = enc(doc)
        for start in range(0, len(doc) - 1, L):
            seq = seq_all[start : start + L + 1]
            table[""].update(seq[1:])
            for i, token in enumerate(seq[1:], 1):
                for key in prefixes(seq, i):
                    if key in wanted:
                        table[key][token] += 1
    assert sum(table[""].values()) == sum(len(d) - 1 for d in docs.values())
    base = np.full(len(vocab), 0.1)
    for c, count in table[""].items():
        base[ord(c)] += count
    base /= base.sum()
    out = []
    for book, frags in encoded.items():
        cache = {}
        for j, seq in enumerate(frags):
            known = correct = han = hits = unknown = 0
            bits = 0.0
            for i, c in enumerate(seq[1:], 1):
                if not ord(c):
                    unknown += 1
                    continue
                keys = tuple(prefixes(seq, i))
                if keys not in cache:
                    p = base.copy()
                    for key in keys:
                        hist = table.get(key)
                        if hist:
                            weight = 2 * len(hist)
                            p *= weight
                            p[list(map(ord, hist))] += list(hist.values())
                            p /= weight + sum(hist.values())
                    cache[keys] = (int(p.argmax()), p)
                guess, p = cache[keys]
                hit = guess == ord(c)
                known += 1
                correct += hit
                bits -= np.log2(p[ord(c)])
                if is_han(vocab[ord(c)]):
                    han += 1
                    hits += hit
            raw_han = sum(is_han(ch) for ch in samples[book][j][1:])
            out.append(dict(model="count5", book=book, fragment=j, targets=L, known=known,
                            correct=correct, han=han, hits=hits, bits=round(float(bits), 9),
                            unknown=unknown, han_all=raw_han))
    return out


def main():
    torch.set_num_threads(2)
    start = time.perf_counter()
    docs = training_docs()
    vocab = vocabulary(docs)
    ids = {c: i for i, c in enumerate(vocab)}
    samples = {b: fragments(book_text(b)) for group in BOOKS.values() for b in group}
    assert all(len(s) == L + 1 for f in samples.values() for s in f)
    model, digest = load_s28()
    rows = gru_rows(model, samples, ids, vocab)
    t_gru = time.perf_counter() - start
    rows += count_rows(docs, samples, vocab)
    split = {b: s for s, group in BOOKS.items() for b in group}
    for r in rows:
        r["split"] = split[r["book"]]
        r["title"] = TITLES[r["book"]]
    order = ["split", "book", "title", "model", "fragment"]
    rows = [{k: r[k] for k in order + [k for k in r if k not in order]} for r in rows]
    write_csv("fragments.csv", rows)
    print("checkpoint", digest, "gru_seconds", round(t_gru, 2),
          "total_seconds", round(time.perf_counter() - start, 2))


if __name__ == "__main__":
    main()
