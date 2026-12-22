"""Detect correlated channels from completed fragments only."""

from collections import deque


class Agreement:
    def __init__(self, window=2, minimum=32, threshold=0.95):
        if window < 1 or minimum < 1 or not 0 < threshold <= 1:
            raise ValueError("invalid detector parameters")
        self.history = deque(maxlen=window)
        self.minimum = minimum
        self.threshold = threshold

    def step(self, matches, joint):
        """Return the prior alarm, then record this fragment's counts."""
        if not 0 <= matches <= joint:
            raise ValueError("invalid agreement counts")
        n = sum(b for _, b in self.history)
        alarm = (
            n >= self.minimum and sum(a for a, _ in self.history) >= self.threshold * n
        )
        self.history.append((matches, joint))
        return alarm
