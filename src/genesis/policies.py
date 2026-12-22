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
    h = model.core(model.emb(x))[0]
    flat = h.flatten(0, 1)
    extra = model.core(torch.zeros_like(flat[:, None]), flat[None].contiguous())[0][
        :, 0
    ]

    def likelihood(z):
        return model.head(z).log_softmax(-1).gather(1, y.reshape(-1, 1)).flatten()

    return flat, likelihood(extra) - likelihood(flat)


def route(model, x, gate, budget, threshold=0.0):
    """Online routing with one vocabulary projection per character."""
    if not 0 <= budget <= x.size(1):
        raise ValueError("Invalid budget")
    left = x.new_full((len(x),), budget)
    state = None
    outputs = []
    actions = []
    for i, token in enumerate(model.emb(x).split(1, dim=1)):
        _, state = model.core(token, state)
        take = ((gate(state[0]) >= threshold) & (left > 0)) | (left == x.size(1) - i)
        idx = take.nonzero().flatten()
        if idx.numel():
            _, extra = model.core(
                torch.zeros_like(token[idx]), state.index_select(1, idx)
            )
            state = state.index_copy(1, idx, extra)
        left = left - take.long()
        outputs.append(state[0])
        actions.append(take.long() + 1)
    return model.head(torch.stack(outputs, 1)), torch.stack(actions, 1)
