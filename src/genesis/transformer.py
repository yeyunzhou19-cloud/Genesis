"""Single-step causal decoder, independent of CharacterModel's tick expansion."""

import math

import torch
from torch import nn
from torch.nn import functional as F


def validate(cfg):
    kv = cfg.kv_heads if cfg.kv_heads is not None else cfg.heads
    if any(
        type(v) is not int or v < 1
        for v in (cfg.layers, cfg.heads, kv, cfg.ffn, cfg.width, cfg.length)
    ):
        raise ValueError("positive integer dimensions required")
    if cfg.width % (2 * cfg.heads) or cfg.heads % kv or not 0 <= cfg.dropout < 1:
        raise ValueError(
            "require even head size, divisible KV groups and valid dropout"
        )


def rotate(x, cos, sin):
    a, b = x.unflatten(-1, (-1, 2)).unbind(-1)
    return (
        torch.stack((a * cos - b * sin, a * sin + b * cos), -1).flatten(-2).to(x.dtype)
    )


class Attention(nn.Module):
    def __init__(self, cfg):
        super().__init__()
        self.h = cfg.heads
        self.k = cfg.kv_heads or self.h
        self.d = cfg.width // self.h
        self.qkv = nn.Linear(cfg.width, (self.h + 2 * self.k) * self.d, bias=False)
        self.out = nn.Linear(cfg.width, cfg.width, bias=False)
        self.dropout = cfg.dropout

    def forward(self, x, cos, sin):
        b, t, w = x.shape
        q, k, v = (
            self.qkv(x)
            .view(b, t, -1, self.d)
            .transpose(1, 2)
            .split([self.h, self.k, self.k], 1)
        )
        q, k = rotate(q, cos, sin), rotate(k, cos, sin)
        if self.k != self.h:
            k, v = (a.repeat_interleave(self.h // self.k, 1) for a in (k, v))
        y = F.scaled_dot_product_attention(
            q, k, v, is_causal=True, dropout_p=self.dropout if self.training else 0.0
        )
        return self.out(y.transpose(1, 2).reshape(b, t, w))


class Block(nn.Module):
    def __init__(self, cfg):
        super().__init__()
        w = cfg.width
        self.pre = nn.RMSNorm(w, eps=1e-6)
        self.attn = Attention(cfg)
        self.mid = nn.RMSNorm(w, eps=1e-6)
        self.up = nn.Linear(w, 2 * cfg.ffn, bias=False)
        self.down = nn.Linear(cfg.ffn, w, bias=False)
        self.drop = nn.Dropout(cfg.dropout)

    def forward(self, x, cos, sin):
        x = x + self.drop(self.attn(self.pre(x), cos, sin))
        gate, value = self.up(self.mid(x)).chunk(2, -1)
        return x + self.drop(self.down(F.silu(gate) * value))


class Transformer(nn.Module):
    def __init__(self, cfg, vocab_size):
        super().__init__()
        validate(cfg)
        self.cfg = cfg
        self.emb = nn.Embedding(vocab_size, cfg.width)
        self.blocks = nn.ModuleList(Block(cfg) for _ in range(cfg.layers))
        self.norm = nn.RMSNorm(cfg.width, eps=1e-6)
        self.head = nn.Linear(cfg.width, vocab_size, bias=False)
        self.head.weight = self.emb.weight
        d = cfg.width // cfg.heads
        angles = torch.outer(
            torch.arange(cfg.length, dtype=torch.float32),
            10000.0 ** (-torch.arange(0, d, 2).float() / d),
        )
        self.register_buffer("cos", angles.cos(), persistent=False)
        self.register_buffer("sin", angles.sin(), persistent=False)
        for p in self.parameters():
            if p.ndim == 2:
                nn.init.normal_(p, std=0.02)
        for block in self.blocks:
            for layer in (block.attn.out, block.down):
                nn.init.normal_(layer.weight, std=0.02 / math.sqrt(2 * cfg.layers))

    def forward(self, x, ticks=None):
        if (
            x.ndim != 2
            or x.dtype not in (torch.int32, torch.int64)
            or not 0 < x.size(1) <= self.cfg.length
        ):
            raise ValueError("expected integer [B,T] within context")
        if ticks is not None and (
            not isinstance(ticks, torch.Tensor)
            or ticks.shape != x.shape
            or ticks.device != x.device
            or ticks.dtype != torch.long
            or not (ticks == 1).all()
        ):
            raise ValueError(
                "Transformer only supports all-one long ticks on input device"
            )
        t = x.size(1)
        z = self.emb(x)
        for block in self.blocks:
            z = block(z, self.cos[:t], self.sin[:t])
        return self.head(self.norm(z))

    @torch.no_grad()
    def generate(self, x, max_new_tokens):
        """Return full sequence, re-encoding the last context window from position zero."""
        if max_new_tokens < 0:
            raise ValueError("negative generation length")
        previous = self.training
        try:
            self.eval()
            for _ in range(max_new_tokens):
                token = self(x[:, -self.cfg.length :])[:, -1].argmax(-1, keepdim=True)
                x = torch.cat((x, token), 1)
            return x
        finally:
            self.train(previous)

    def parameter_count(self):
        return sum(p.numel() for p in self.parameters())

    def estimate_flops(self, t):
        """Dense forward per sequence. Includes full attention squares, excludes elementwise ops."""
        c = self.cfg
        if not 0 < t <= c.length:
            raise ValueError("invalid length")
        w = c.width
        return (
            2
            * t
            * (
                self.emb.num_embeddings * w
                + c.layers
                * (
                    2 * w * w
                    + 2 * w * (w // c.heads) * (c.kv_heads or c.heads)
                    + 3 * w * c.ffn
                    + 2 * t * w
                )
            )
        )
