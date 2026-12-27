import argparse
import hashlib
import os
import random
import tomllib
from dataclasses import asdict, dataclass
from pathlib import Path

import torch
from torch.nn import functional as F

from .evaluation import accuracy, save
from .registry import build_model


@dataclass(frozen=True)
class Config:
    model: str = "gru"
    width: int = 196
    batch: int = 80
    length: int = 64
    lr: float = 0.001
    steps: int = 1258
    interval: int = 50
    patience: int = 0
    device: str = "cpu"

    shared_windows: bool = False
    layers: int = 2
    heads: int = 4
    kv_heads: int | None = None
    ffn: int = 160
    dropout: float = 0.0
    tick_policy: str = "auto"

    def __post_init__(self):
        if self.tick_policy not in ("auto", "one", "random"):
            raise ValueError("Invalid tick policy")
        if self.model == "transformer":
            from .transformer import validate

            validate(self)
            if self.tick_policy == "random":
                raise ValueError("Transformer requires single steps")
        if (
            min(self.width, self.batch, self.length, self.lr, self.steps, self.interval)
            <= 0
            or self.patience < 0
            or self.model not in ("ctm", "gru", "transformer")
        ):
            raise ValueError("Invalid training configuration")


def checkpoint(path, state):
    tmp = path.with_suffix(".tmp")
    torch.save(state, tmp)
    os.replace(tmp, path)


def train(text, cfg, seed, out, resume=False, stop_at=None, *, on_step=None):
    device = torch.device(cfg.device)
    out = Path(out) / str(seed)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "last.pt"
    if path.exists() and not resume:
        raise FileExistsError(f"{path} exists, use --resume or change --out")
    cut = int(0.9 * len(text))
    vocab = sorted(set(text[:cut]))
    ids = {c: i + 1 for i, c in enumerate(vocab)}
    data = torch.tensor([ids.get(c, 0) for c in text], dtype=torch.long)
    if len(data) - cut <= cfg.length:
        raise ValueError("Need a longer UTF-8 corpus")
    windows = data[:cut].unfold(0, cfg.length + 1, 1)
    val = data[cut:].unfold(0, cfg.length + 1, cfg.length)[: cfg.batch].to(device)
    signature = (asdict(cfg), seed, hashlib.sha256(text.encode()).hexdigest())
    torch.manual_seed(seed)
    random.seed(seed)
    model = build_model(cfg, len(vocab) + 1).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=cfg.lr)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(opt, cfg.steps)
    accelerator = {"cuda": torch.cuda, "mps": torch.mps}.get(device.type)
    history = []
    best = float("inf")
    stale = start = 0
    if resume:
        state = torch.load(path, map_location="cpu", weights_only=True)
        old = state["signature"][0]
        old.setdefault("model", "gru")
        if old["model"] in ("gru", "ctm") and not set(old).intersection(
            (
                "layers",
                "heads",
                "kv_heads",
                "ffn",
                "dropout",
                "tick_policy",
                "shared_windows",
            )
        ):
            old.update(
                shared_windows=False,
                layers=2,
                heads=4,
                kv_heads=None,
                ffn=160,
                dropout=0.0,
                tick_policy="auto",
            )
        if state["signature"] != signature:
            raise ValueError("Checkpoint input or configuration differs")
        model.load_state_dict(state["model"])
        opt.load_state_dict(state["optimizer"])
        scheduler.load_state_dict(state["scheduler"])
        history, best, stale, start = (
            state[k] for k in ("history", "best", "stale", "step")
        )
        random.setstate(state["python"])
        torch.set_rng_state(state["cpu"])
        if accelerator:
            accelerator.set_rng_state(
                state["accelerator"], device=device
            ) if device.type == "cuda" else accelerator.set_rng_state(
                state["accelerator"]
            )
    for step in range(start + 1, cfg.steps + 1):
        if cfg.patience and stale >= cfg.patience:
            break
        # Separate deterministic sampler so different model sizes see identical windows.
        generator = (
            torch.Generator().manual_seed(seed * 1000003 + step)
            if cfg.shared_windows
            else None
        )
        indices = torch.randint(len(windows), (cfg.batch,), generator=generator)
        batch = windows[indices].to(device)
        ticks = None
        if cfg.model != "transformer" and cfg.tick_policy != "one":
            ticks = torch.randint(1, 3, (cfg.batch, cfg.length)).to(device)
        opt.zero_grad(set_to_none=True)
        loss = F.cross_entropy(
            model(batch[:, :-1], ticks).transpose(1, 2), batch[:, 1:]
        )
        if not torch.isfinite(loss):
            raise FloatingPointError("nonfinite loss")
        loss.backward()
        norm = torch.nn.utils.clip_grad_norm_(
            model.parameters(), 1, error_if_nonfinite=True
        )
        opt.step()
        scheduler.step()
        if on_step is not None:
            on_step(step, indices, loss.item(), norm.item())
        validate = step % cfg.interval == 0 or step == cfg.steps
        if validate:
            with torch.no_grad():
                model.eval()
                p = model(val[:, :-1])
                model.train()
                score = F.cross_entropy(p.transpose(1, 2), val[:, 1:]).item()
                if not torch.isfinite(torch.tensor(score)):
                    raise FloatingPointError("nonfinite validation")
                history.append(
                    dict(
                        step=step,
                        loss=loss.item(),
                        validation=score,
                        accuracy=accuracy(p, val[:, 1:]),
                    )
                )
            if score < best:
                best, stale = score, 0
                checkpoint(
                    out / "best.pt",
                    dict(
                        model=model.state_dict(),
                        vocab=vocab,
                        step=step,
                        signature=signature,
                    ),
                )
            else:
                stale += 1
        if validate or step == stop_at:
            rng = None
            if accelerator:
                rng = (
                    accelerator.get_rng_state(device)
                    if device.type == "cuda"
                    else accelerator.get_rng_state()
                )
            checkpoint(
                path,
                dict(
                    signature=signature,
                    model=model.state_dict(),
                    vocab=vocab,
                    optimizer=opt.state_dict(),
                    scheduler=scheduler.state_dict(),
                    step=step,
                    history=history,
                    best=best,
                    stale=stale,
                    python=random.getstate(),
                    cpu=torch.get_rng_state(),
                    accelerator=rng,
                ),
            )
            if history:
                save(out / "metrics.csv", history)
        if step == stop_at:
            break
    return model


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("runs"))
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--device", choices=["cpu", "mps", "cuda"])
    parser.add_argument("--seeds", type=int, nargs="+")
    args = parser.parse_args()
    options = tomllib.loads(args.config.read_text(encoding="utf-8"))
    seeds = options.pop("seeds", [42])
    if args.device:
        options["device"] = args.device
    torch.set_num_threads(1)
    for seed in args.seeds or seeds:
        folder = args.out / str(seed)
        train(
            args.corpus.read_text(encoding="utf-8"),
            Config(**options),
            seed,
            args.out,
            args.resume and (folder / "last.pt").exists(),
        )
        print(folder)
