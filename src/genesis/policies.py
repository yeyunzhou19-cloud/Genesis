"""Predict immediate log-likelihood gain from one extra step."""

import torch
from torch import nn


class GainGate(nn.Module):
    def __init__(self, width):
        super().__init__()
        self.score = nn.Linear(width, 1)

    def forward(self, h):
        return self.score(h).squeeze(-1)


@torch.no_grad()
def examples(model, x, y):
    """Offline targets only. The initial trajectory uses a single step."""
    state = model.initial(len(x))
    first, second = [], []
    for token in model.emb(x).unbind(1):
        h, state = model.step(token, state)
        extra, _ = model.step(torch.zeros_like(token), state)
        first.append(h)
        second.append(extra)
    flat = torch.stack(first, 1).flatten(0, 1)
    extra = torch.stack(second, 1).flatten(0, 1)

    def likelihood(z):
        return model.head(z).log_softmax(-1).gather(1, y.reshape(-1, 1)).flatten()

    return flat, likelihood(extra) - likelihood(flat)


def route(model, x, gate, budget, threshold=0.0):
    """Online routing with one vocabulary projection per character."""
    if not 0 <= budget <= x.size(1):
        raise ValueError("Invalid budget")
    left = x.new_full((len(x),), budget)
    state = model.initial(len(x))
    outputs, actions = [], []
    for i, token in enumerate(model.emb(x).unbind(1)):
        h, state = model.step(token, state)
        take = ((gate(h) >= threshold) & (left > 0)) | (left == x.size(1) - i)
        idx = take.nonzero().flatten()
        if idx.numel():
            subset = tuple(v.index_select(0, idx) for v in state)
            extra, updated = model.step(torch.zeros_like(token[idx]), subset)
            h = h.index_copy(0, idx, extra)
            state = tuple(
                v.index_copy(0, idx, u) for v, u in zip(state, updated, strict=True)
            )
        left = left - take.long()
        outputs.append(h)
        actions.append(take.long() + 1)
    return model.head(torch.stack(outputs, 1)), torch.stack(actions, 1)
