"""S40 full pass using S28 window order."""

import argparse
import time
from pathlib import Path

import torch
from torch.nn import functional as F

from experiments.s28.scale import FULL, corpus, stream
from genesis.evaluation import save
from genesis.models import CTM
from genesis.training import checkpoint

ROOT = Path(__file__).resolve().parent
RUN = ROOT.parents[1] / "runs" / "s40"
WIDTH = 1276


def train(resume):
    RUN.mkdir(exist_ok=True, parents=True)
    torch.set_num_threads(2)
    torch.manual_seed(42)
    docs, vocab = corpus()
    batches = stream(docs, vocab).split(80)
    assert len(batches) == 1258
    model = CTM(width=WIDTH)
    assert sum(p.numel() for p in model.parameters()) == 10017324
    opt = torch.optim.AdamW(model.parameters(), lr=0.001)
    path = RUN / "last.pt"
    trace = []
    if resume:
        state = torch.load(path, weights_only=True)
        assert state["digest"] == FULL and state["vocab"] == vocab
        model.load_state_dict(state["model"])
        opt.load_state_dict(state["optimizer"])
        torch.set_rng_state(state["rng"])
        trace = state["trace"]
        assert all(int(v["step"]) == len(trace) for v in opt.state.values())
        del state
    elif path.exists():
        raise FileExistsError("Use --resume")
    start = time.perf_counter() - (trace[-1]["seconds"] if trace else 0)
    targets = 0
    for step, b in enumerate(batches, 1):
        targets += int((b[:, 1:] != -100).sum())
        if step <= len(trace):
            assert trace[step - 1]["targets"] == targets
            continue
        opt.zero_grad(set_to_none=True)
        loss = F.cross_entropy(
            model(b[:, :-1].clamp_min(0)).flatten(0, 1), b[:, 1:].flatten()
        )
        loss.backward()
        norm = torch.nn.utils.clip_grad_norm_(
            model.parameters(), 1, error_if_nonfinite=True
        )
        opt.step()
        trace.append(
            {
                "step": step,
                "targets": targets,
                "loss": loss.item(),
                "grad": norm.item(),
                "seconds": time.perf_counter() - start,
            }
        )
        if step in (1, 1258) or step % 25 == 0:
            if step in (250, 1258):
                checkpoint(RUN / f"ctm-{step}.pt", model.state_dict())
            checkpoint(
                path,
                {
                    "model": model.state_dict(),
                    "optimizer": opt.state_dict(),
                    "rng": torch.get_rng_state(),
                    "trace": trace,
                    "digest": FULL,
                    "vocab": vocab,
                },
            )
            save(RUN / "train.csv", trace)
            print(trace[-1], flush=True)
    assert targets == 6439616
    save(ROOT / "train.csv", trace)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--resume", action="store_true")
    train(parser.parse_args().resume)
