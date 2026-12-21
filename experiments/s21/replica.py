"""Replay S20 changing only the initialization seed. Write locally."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / 's20'))
import train20 as base

SEED = 43
RUNS = ROOT / 'runs'


def train(kind):
    RUNS.mkdir(exist_ok=True)
    base.RUNS = RUNS
    base.s.SEED = SEED
    for mode in base.MODES:
        base.fit(kind, mode)


if __name__ == '__main__':
    for name in sys.argv[1:]:
        train(name)
