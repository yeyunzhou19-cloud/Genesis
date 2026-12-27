"""Run prepare on H0, then resume on H1 in the same workspace."""

import argparse
from pathlib import Path
from shutil import copytree

import torch

from genesis.training import Config, train


def compare(a, b):
    if isinstance(a, torch.Tensor):
        assert torch.equal(a, b)
    elif isinstance(a, dict):
        assert a.keys() == b.keys()
        for key in a:
            compare(a[key], b[key])
    elif isinstance(a, (tuple, list)):
        for x, y in zip(a, b, strict=True):
            compare(x, y)
    else:
        assert a == b


def run(root, prepare):
    torch.set_num_threads(1)
    text = "天地玄黄宇宙洪荒" * 50
    cfg = Config(width=12, length=6, batch=4, steps=5, interval=1)
    if prepare:
        for folder, n in [("old", 4), ("old-ref", 5)]:
            train(text, cfg, 42, root / folder, stop_at=n)
        return

    def load(name):
        return torch.load(root / name / "42/last.pt", weights_only=True)

    old = load("old")
    assert old["step"] == 4 and "layers" not in old["signature"][0]
    copytree(root / "old", root / "legacy-resume")
    print("before", old["step"], old["signature"])
    train(text, cfg, 42, root / "legacy-resume", True)
    a, b = load("legacy-resume"), load("old-ref")
    assert a["step"] == 5
    print("after", a["step"], a["signature"])
    assert a.keys() == b.keys()
    for k in a:
        if k != "signature":
            compare(a[k], b[k])
            print(k, "identical")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--prepare", action="store_true")
    args = parser.parse_args()
    run(args.folder, args.prepare)
