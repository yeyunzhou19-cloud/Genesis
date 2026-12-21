"""Zero-extra-head causal online blank-step allocation for S26.

Unlike S25 (which called model.head twice for selected steps, ~1.5x head cost),
S26 computes step-allocation scores directly from the hidden state `y` so that
every position invokes `model.head` exactly once (1.0x head projections).
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "s24"))
import evaluate24 as old  # noqa: E402
from train24 import FULL, base, ev, s, torch, variable  # noqa: E402

POLICIES = ("hnorm", "hdelta")
RANDOM_SEEDS = (240000, 260001, 260002)
RANDOM_MODES = tuple(f"random_{i}" for i in range(1, len(RANDOM_SEEDS) + 1))
CONTROLS = (*RANDOM_MODES, "alt12", "alt21")
ALL_MODES = POLICIES + CONTROLS


def step(model, token, state):
    if isinstance(model, s.Single):
        return model.cell(token, state)
    y, h = model.core(token[:, None], state[0].unsqueeze(0).contiguous())
    return y[:, 0], (h[0],)


def score_hidden(y, prev_y, policy: str):
    """Score urgency purely from causal hidden states (no model.head call)."""
    if policy == "hnorm":
        return y.float().norm(dim=-1)
    if policy == "hdelta":
        if prev_y is None:
            return y.float().norm(dim=-1)
        return (y - prev_y).float().norm(dim=-1)
    raise ValueError(f"Unknown policy: {policy}")


def fixed_steps(mode: str, book: int, size: int):
    if mode in ("alt12", "alt21"):
        return old.steps(mode, book, size)
    if mode in RANDOM_MODES:
        idx = int(mode.split("_")[1]) - 1
        seed_base = RANDOM_SEEDS[idx]
        g = torch.Generator().manual_seed(seed_base + book)
        return old.schedule(torch.full((size,), s.L), size * s.L // 2, g)
    raise ValueError(f"Unknown control mode: {mode}")


@torch.no_grad()
def run(model, x, mode: str, table=None, fixed=None, collect: bool = False):
    """Run causal inference under an exact 32-extra-step budget with 1.0x head calls."""
    batch, length = x.shape
    online = mode in POLICIES
    if length != 64 or (online and table is None) or (not online and fixed is None):
        raise ValueError("Expected 64 inputs and a calibration table or a fixed schedule")

    emb = model.emb(x)
    device = emb.device
    if isinstance(model, s.Single):
        state = tuple(v.expand(batch, *v.shape[1:]).to(device) for v in model.cell.initialize_state())
    else:
        state = (emb.new_zeros(batch, model.core.hidden_size),)

    left = torch.full((batch,), length // 2, dtype=torch.long, device=device)
    if table is not None:
        table = table.to(device)
    if fixed is not None:
        fixed = fixed.to(device)

    outputs, actions, collected = [], [], []
    prev_y = None
    for i, token in enumerate(emb.unbind(1)):
        y, state = step(model, token, state)
        if online or collect:
            if collect:
                collected.append((y.detach(), prev_y.detach() if prev_y is not None else None))
        if online:
            urgency = score_hidden(y, prev_y, mode)
            choose = urgency >= table[i, left]
        else:
            choose = fixed[:, i] == 2

        idx = choose.nonzero(as_tuple=True)[0]
        if len(idx):
            small = tuple(v.index_select(0, idx) for v in state)
            extra, updated = step(model, token.new_zeros(len(idx), token.size(1)), small)
            for v, u in zip(state, updated):
                v.index_copy_(0, idx, u)
            y_out = y.index_copy(0, idx, extra)
        else:
            y_out = y

        outputs.append(model.head(y_out))
        actions.append(choose)
        left -= choose.long()
        prev_y = y_out

    assert not left.any(), "Recurrent budget not exhausted exactly"
    return (
        torch.stack(outputs, 1),
        torch.stack(actions, 1).long() + 1,
        collected if collect else None,
    )


def calibrate(model, val_fragments: int = 32):
    """Estimate hidden-state urgency quantiles on the validation book under random scheduling."""
    x = s.fragments(s.VAL, val_fragments)[:, :-1]
    fixed = fixed_steps("random_1", s.VAL, len(x))
    _, _, collected = run(model, x, "random_1", fixed=fixed, collect=True)
    tables = {}
    for name in POLICIES:
        per_pos = [score_hidden(y, prev_y, name) for y, prev_y in collected]
        scores = torch.stack(per_pos, 1).flatten().sort().values
        n_scores = len(scores)
        table = torch.full((64, 33), float("inf"))
        for i in range(64):
            remaining = 64 - i
            for left in range(1, min(remaining, 32) + 1):
                if left == remaining:
                    table[i, left] = -float("inf")
                else:
                    q_idx = (n_scores * (remaining - left)) // remaining
                    table[i, left] = scores[min(q_idx, n_scores - 1)]
        tables[name] = table
    return tables
