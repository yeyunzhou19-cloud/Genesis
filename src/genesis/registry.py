"""Explicit architecture selection, with lazy backends."""


def build_model(cfg, vocab_size):
    if cfg.model == "transformer":
        from .transformer import Transformer

        return Transformer(cfg, vocab_size)
    if cfg.model in ("ctm", "gru"):
        from .models import CTM, GRU

        return {"gru": GRU, "ctm": CTM}[cfg.model](vocab_size, cfg.width)
    raise ValueError(f"Unknown architecture {cfg.model!r}")
