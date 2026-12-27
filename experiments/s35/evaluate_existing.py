"""Evaluate archived ~1M CTM checkpoints on the S34 old and new test books.

One step per character, S34 metric definitions (see experiments/s34/evaluate.py).
Output: existing.csv, one row per checkpoint, book and fragment.
"""

import time

import torch

from .common import ARCHIVED, L, NEW_TEST, OLD_TEST, TITLES, load_archived, samples, vocab_old, write_csv

SPLIT = {b: "old" for b in OLD_TEST} | {b: "new" for b in NEW_TEST}


@torch.inference_mode()
def score(model, frags_by_book, ids, vocab, name):
    han = torch.tensor([len(c) == 1 and "\u4e00" <= c <= "\u9fff" for c in vocab])
    out = []
    for book, frags in frags_by_book.items():
        batch = torch.stack([torch.tensor([ids.get(c, 0) for c in s]) for s in frags])
        rows = []
        for b in batch.split(16):
            x, y = b[:, :-1], b[:, 1:]
            p = model(x).softmax(-1)
            hit = p.argmax(-1) == y
            valid = y != 0
            bits = -p.gather(2, y[..., None]).squeeze(-1).double().log2()
            assert torch.isfinite(bits).all()
            rows.extend(zip(*(v.sum(1).tolist() for v in (
                valid, hit & valid, han[y], hit & han[y], bits * valid, ~valid))))
        for j, (n, c, h, t, bits, u) in enumerate(rows):
            raw_han = sum("\u4e00" <= ch <= "\u9fff" for ch in frags[j][1:])
            out.append(dict(model=name, split=SPLIT[book], book=book, title=TITLES[book],
                            fragment=j, targets=L, known=n, correct=c, han=h, hits=t,
                            bits=round(bits, 9), unknown=u, han_all=raw_han))
    return out


def main():
    torch.set_num_threads(4)
    start = time.perf_counter()
    vocab = vocab_old()
    ids = {c: i for i, c in enumerate(vocab)}
    frags = samples()
    assert all(len(s) == L + 1 for f in frags.values() for s in f)
    rows, hashes = [], {}
    for key in ARCHIVED:
        model, digest = load_archived(key)
        hashes[key] = digest
        rows += score(model, frags, ids, vocab, key)
        print(key, digest, round(time.perf_counter() - start, 1), flush=True)
    write_csv("existing.csv", rows)
    import json
    from .common import ROOT
    (ROOT / "runs").mkdir(exist_ok=True)
    (ROOT / "runs" / "existing_hashes.json").write_text(json.dumps(hashes, indent=2) + "\n")


if __name__ == "__main__":
    main()
