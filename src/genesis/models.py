import torch
from torch import nn


class GRU(nn.Module):
    """S18-compatible character model with S24 variable depth."""

    def __init__(self, vocab_size=2000, width=196):
        super().__init__()
        self.emb = nn.Embedding(vocab_size, width)
        self.core = nn.GRU(width, width, batch_first=True)
        self.head = nn.Sequential(nn.LayerNorm(width), nn.Linear(width, vocab_size))

    def forward(self, x, ticks=None):
        if ticks is None:
            return self.head(self.core(self.emb(x))[0])
        if (
            ticks.shape != x.shape
            or ticks.dtype != torch.long
            or not ((ticks >= 1) & (ticks <= 2)).all()
        ):
            raise ValueError("Expected one or two steps per input")
        ends = ticks.cumsum(1)
        rows = torch.arange(len(x), device=x.device)[:, None]
        seq = self.emb.weight.new_zeros(
            len(x), int(ends[:, -1].max()), self.emb.embedding_dim
        )
        seq[rows, ends - ticks] = self.emb(x)
        hidden = self.core(seq)[0]
        return self.head(hidden[rows, ends - 1])
