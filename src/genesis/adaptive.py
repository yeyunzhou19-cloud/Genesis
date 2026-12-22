"""Compare recent agreement to a frozen, unlabeled warmup."""

from collections import deque
from math import sqrt


def interval(k, n):
    """Wilson bounds used as heuristic scores for dependent observations."""
    if not n:
        return 0.0, 1.0
    margin = 3 * sqrt(k * (1 - k / n) + 2.25)
    return (k + 4.5 - margin) / (n + 9), (k + 4.5 + margin) / (n + 9)


class Adaptive:
    def __init__(self, warmup=32):
        if warmup < 1:
            raise ValueError("empty warmup")
        self.remaining = warmup
        self.matches = self.joint = 0
        self.history = deque(maxlen=2)

    def step(self, matches, joint):
        if not 0 <= matches <= joint:
            raise ValueError("invalid counts")
        alarm = False
        if self.remaining:
            self.matches += matches
            self.joint += joint
            self.remaining -= 1
        else:
            k = sum(x for x, _ in self.history)
            n = sum(y for _, y in self.history)
            alarm = interval(k, n)[0] > interval(self.matches, self.joint)[1]
        self.history.append((matches, joint))
        return alarm
