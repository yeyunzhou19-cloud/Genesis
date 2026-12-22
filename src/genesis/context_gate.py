"""Features available before the next token is revealed."""

import torch
from torch import nn


def encode(p, hidden, evidence, first, raw):
    parts = []
    for token in (first, raw):
        prob = p.gather(1, token[:, None])
        parts.extend([prob.log(), (p > prob).sum(1, keepdim=True).float().log1p()])
    for votes in evidence:
        n = votes.sum(1, keepdim=True)
        parts.extend(
            [votes.gather(1, t[:, None]) / n.clamp_min(1) for t in (first, raw)]
        )
        parts.append(n.log1p())
    return torch.cat([*parts, hidden], 1)


def gate(width):
    return nn.Sequential(nn.Linear(width, 8), nn.Tanh(), nn.Linear(8, 1), nn.Flatten(0))
