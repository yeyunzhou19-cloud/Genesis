"""Evaluate CTMs trained by experiments.s35.train on the S34 old and new test books.

One step per character, S34 metric definitions. Reads finished runs from runs/
(ctm<width>-<data>-<seed>.pt plus its .json). Output: trained.csv.
"""

import hashlib
import json
import time

import torch

from genesis.models import CTM

from .common import L, LOCAL, NEW_TEST, OLD_TEST, PARAMS, TITLES, samples, vocab_old, write_csv
from .evaluate_existing import score


def main():
    torch.set_num_threads(4)
    start = time.perf_counter()
    vocab = vocab_old()
    ids = {c: i for i, c in enumerate(vocab)}
    frags = samples()
    assert all(len(s) == L + 1 for f in frags.values() for s in f)
    rows, info = [], {}
    # Skip the in-progress checkpoint metadata (*.progress.json), which has no weights hash.
    runs = sorted(q for q in LOCAL.glob("ctm*-*-*.json") if not q.name.endswith(".progress.json"))
    if not runs:
        raise FileNotFoundError("no finished S35 training runs")
    for meta_path in runs:
        meta = json.loads(meta_path.read_text())
        weights = LOCAL / f"{meta['tag']}.pt"
        digest = hashlib.sha256(weights.read_bytes()).hexdigest()
        if digest != meta["weights_sha256"]:
            raise ValueError(f"weights changed: {weights}")
        model = CTM(width=meta["width"])
        model.load_state_dict(torch.load(weights, weights_only=True))
        assert sum(p.numel() for p in model.parameters()) == PARAMS[meta["width"]]
        name = f"s35_ctm_{'10m' if meta['width'] > 1000 else '1m'}_{meta['data']}_seed{meta['seed']}"
        rows += score(model.eval(), frags, ids, vocab, name)
        info[name] = dict(meta, sha256=digest)
        print(name, digest, round(time.perf_counter() - start, 1), flush=True)
    write_csv("trained.csv", rows)
    (LOCAL / "trained_runs.json").write_text(json.dumps(info, indent=2) + "\n")


if __name__ == "__main__":
    main()
