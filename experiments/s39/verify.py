"""Reload local checkpoints and reproduce final per-fragment counts and bits."""

import argparse
import csv
import hashlib
import math
from pathlib import Path

import torch

from experiments.s39.train import CONFIG, LOCAL, ROOT, STEPS, corpus, evaluate


def verify(folder):
    torch.set_num_threads(2)
    batches, test, han = corpus()
    digest = hashlib.sha256(batches.numpy().tobytes()).hexdigest()
    for cls, width in CONFIG:
        for seed in (39, 40):
            tag = f"{cls.__name__}-{width}-{seed}"
            state = torch.load(
                folder / f"{tag}.pt", map_location="cpu", weights_only=True
            )
            assert state["digest"] == digest
            net = cls(width=width)
            net.load_state_dict(state["model"])
            with (ROOT / f"{tag}.csv").open(encoding="utf-8") as f:
                ref = [r for r in csv.DictReader(f) if int(r["step"]) == STEPS]
            assert len(ref) == 768
            for r, s in zip(evaluate(net, test, han, {}), ref, strict=True):
                for k in ("book", "mode", "fragment", "known", "han", "hits"):
                    assert str(r[k]) == s[k], (tag, k, r[k], s[k])
                assert math.isclose(r["bits"], float(s["bits"]), abs_tol=0.001)
            print(tag, "OK", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--folder", type=Path, default=LOCAL)
    verify(parser.parse_args().folder)
