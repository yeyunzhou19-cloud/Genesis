"""Bounded observation store with exact suffix lookup and versioned correction."""

import json
import torch
from collections import Counter, OrderedDict, defaultdict


def keys(prefix):
    for n in range(min(5, len(prefix)), 1, -1):
        key = tuple(prefix[-n:])
        if 0 not in key:
            yield key


class Memory:
    def __init__(self, capacity):
        if capacity < 1:
            raise ValueError(capacity)
        self.capacity = capacity
        self.version = 0
        self.rows = OrderedDict()
        self.index = defaultdict(Counter)

    def _adjust(self, prefix, value, delta):
        for key in keys(prefix):
            counts = self.index[key]
            counts[value] += delta
            if not counts[value]:
                del counts[value]
            if not counts:
                del self.index[key]

    def write(self, prefix, value):
        prefix = tuple(prefix[-5:])
        if value <= 0 or not any(keys(prefix)):
            raise ValueError("Need a known target and a usable suffix")
        if len(self.rows) == self.capacity:
            _, (old, token, _) = self.rows.popitem(last=False)
            self._adjust(old, token, -1)
        self.version += 1
        self.rows[self.version] = (prefix, value, False)
        self._adjust(prefix, value, 1)
        return self.version

    def confirm(self, ticket, value):
        if value <= 0:
            raise ValueError(value)
        row = self.rows.get(ticket)
        if row is None or row[2]:
            return False
        prefix, old, _ = row
        if old != value:
            self._adjust(prefix, old, -1)
            self._adjust(prefix, value, 1)
        self.rows[ticket] = (prefix, value, True)
        return True

    def read(self, prefix):
        for key in keys(prefix):
            if key in self.index:
                return self.index[key].copy()
        return Counter()

    def dump(self):
        return json.dumps(
            [self.capacity, self.version, list(self.rows.items())],
            separators=(",", ":"),
        )

    @classmethod
    def restore(cls, snapshot):
        size, version, items = json.loads(snapshot)
        mem = cls(size)
        if not 0 <= len(items) == min(size, version):
            raise ValueError("Invalid snapshot length")
        for expected, (ticket, (prefix, value, checked)) in enumerate(
            items, version - len(items) + 1
        ):
            if (
                ticket != expected
                or not 2 <= len(prefix) <= 5
                or value <= 0
                or not any(keys(prefix))
            ):
                raise ValueError("Invalid observation")
            mem.rows[ticket] = (tuple(prefix), value, checked)
            mem._adjust(prefix, value, 1)
        mem.version = version
        return mem


@torch.no_grad()
def blend(logits, inputs, memory, weight=0.35):
    """Return S26 probabilities. Read only the observed prefix of each row."""
    if not 0 <= weight <= 1 or logits.shape[:-1] != inputs.shape or inputs.ndim != 2:
        raise ValueError("Invalid mixture weight or shape")
    probs = logits.softmax(-1)
    for row, tokens in enumerate(inputs.tolist()):
        for i in range(1, len(tokens) + 1):
            counts = memory.read(tokens[max(0, i - 5) : i])
            if counts:
                if min(counts) < 1 or max(counts) >= logits.size(-1):
                    raise ValueError("Memory token outside model vocabulary")
                p = probs[row, i - 1]
                p.mul_(1 - weight)
                p[list(counts)] += weight * (
                    p.new_tensor(list(counts.values())) / sum(counts.values())
                )
    return probs
