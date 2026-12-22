import torch
from torch import nn


class CharacterModel(nn.Module):
    def forward(self, x, ticks=None):
        if ticks is None:
            return self.head(self.sequence(self.emb(x)))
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
        hidden = self.sequence(seq)
        return self.head(hidden[rows, ends - 1])


class GRU(CharacterModel):
    """S18-compatible character model with S24 variable depth."""

    def __init__(self, vocab_size=2000, width=196):
        super().__init__()
        self.emb = nn.Embedding(vocab_size, width)
        self.core = nn.GRU(width, width, batch_first=True)
        self.head = nn.Sequential(nn.LayerNorm(width), nn.Linear(width, vocab_size))

    def sequence(self, seq):
        return self.core(seq)[0]

    def initial(self, batch):
        return (self.emb.weight.new_zeros(batch, self.emb.embedding_dim),)

    def step(self, token, state):
        y, h = self.core(token[:, None], state[0][None].contiguous())
        return y[:, 0], (h[0],)


class CTM(CharacterModel):
    """Adapter for the separately installed S3 upstream cell."""

    def __init__(self, vocab_size=2000, width=216):
        super().__init__()
        from models.cells.ctm import ContinuousThoughtMachine

        self.emb = nn.Embedding(vocab_size, width)
        self.cell = ContinuousThoughtMachine(width, width, 4, 0.0)
        with torch.no_grad():
            self.cell(torch.zeros(1, width), self.cell.initialize_state())
        self.head = nn.Sequential(nn.LayerNorm(width), nn.Linear(width, vocab_size))

    def initial(self, batch):
        return tuple(
            v.expand(batch, *v.shape[1:]) for v in self.cell.initialize_state()
        )

    def step(self, token, state):
        return self.cell(token, state)

    def sequence(self, seq):
        state = self.initial(len(seq))
        outputs = []
        for token in seq.unbind(1):
            h, state = self.step(token, state)
            outputs.append(h)
        return torch.stack(outputs, 1)
