"""Explicit architecture selection, with lazy backends."""


def build_model(cfg, vocab_size):
    if cfg.model == "transformer":
        from .transformer import Transformer

        return Transformer(cfg, vocab_size)
    if cfg.model in ("ctm", "gru"):
        from .models import CTM, GRU

        return {"gru": GRU, "ctm": CTM}[cfg.model](vocab_size, cfg.width)
    raise ValueError(f"Unknown architecture {cfg.model!r}")


def load_checkpoint(path):
    """Restore an inference model and its ordered vocabulary from best.pt or last.pt."""
    import torch

    from .training import Config

    saved = torch.load(path, map_location="cpu", weights_only=True)
    cfg = Config(**saved["signature"][0])
    model = build_model(cfg, len(saved["vocab"]) + 1)
    model.load_state_dict(saved["model"])
    return model.eval(), saved["vocab"]
