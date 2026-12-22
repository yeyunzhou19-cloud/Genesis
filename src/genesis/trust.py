"""Predict whether extra evidence will help from previous fragments."""

import torch
from torch import nn


def features(history):
    if len(history) < 32:
        raise ValueError("need 32 warmup fragments")

    def stats(rows):
        matches = sum(m for m, _ in rows)
        n = sum(j for _, j in rows)
        return matches / max(1, n), n / (64 * len(rows))

    base, density = stats(history[:32])
    recent, joint = stats(history[-2:])
    last, coverage = stats(history[-1:])
    return [recent, joint, last, coverage, recent - base, joint - density]


def network():
    return nn.Sequential(nn.Linear(6, 8), nn.Tanh(), nn.Linear(8, 1), nn.Flatten(0))


def fit(x, counts, seed):
    torch.manual_seed(seed)
    net = network()
    opt = torch.optim.Adam(net.parameters(), lr=0.03)
    fixed, broken = counts.unbind(1)
    for _ in range(200):
        z = net(x)
        loss = (
            fixed * nn.functional.softplus(-z) + broken * nn.functional.softplus(z)
        ).sum() / counts.sum().clamp_min(1)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        nn.utils.clip_grad_norm_(net.parameters(), 1.0, error_if_nonfinite=True)
        opt.step()
    return net.eval()
