import csv
from pathlib import Path

import torch


def save(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


@torch.no_grad()
def accuracy(logits, y):
    return (logits.argmax(-1) == y).float().mean().item()
