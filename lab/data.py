"""Toy sequences with random reset points and reversed direction under shift."""
from pathlib import Path
import random

def sequence(seed, size, sign):
    rng = random.Random(seed)
    x = 0
    tokens = []
    for _ in range(size):
        x = rng.randrange(8) if rng.random() < .15 else (x+sign)%8
        tokens.append(str(x))
    return "".join(tokens)

if __name__ == "__main__":
    root = Path("runs/lab-fixtures")
    root.mkdir(parents=True, exist_ok=True)
    for index, name in enumerate(("train", "id", "ood")):
        with (root/name).open("x") as f:
            f.write(sequence(index, 4097 if index == 0 else 513, -1 if index == 2 else 1))
