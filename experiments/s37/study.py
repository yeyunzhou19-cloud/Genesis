"""Train only on earlier windows of other books."""

from collections import defaultdict
from pathlib import Path

import torch

from genesis.context_gate import gate
from genesis.evaluation import save

ROOT = Path(__file__).resolve().parent


def fit(x, y, seed):
    torch.manual_seed(seed)
    model = gate(x.shape[1])
    opt = torch.optim.AdamW(model.parameters(), lr=0.01)
    for _ in range(80):
        loss = torch.nn.functional.softplus(-model(x) * y).mean()
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1, error_if_nonfinite=True)
        opt.step()
    return model.eval()


def fold(rows, book):
    tr = [r for r in rows if r[0] != book and r[1] == "train"]
    te = [r for r in rows if r[0] == book and r[1] == "test"]
    return tr, te


def run():
    torch.set_num_threads(1)
    rows = torch.load(ROOT / "edits.pt", weights_only=True)
    weights = {}
    totals = defaultdict(lambda: torch.zeros(4, dtype=torch.long))
    for book in sorted({r[0] for r in rows}):
        tr, te = fold(rows, book)
        x = torch.cat([r[4] for r in tr])
        y = torch.cat([r[5] for r in tr])
        x, y = x[y != 0], y[y != 0]
        mu = x.mean(0)
        sd = x.std(0).clamp_min(0.001)
        assert torch.isfinite(x).all()
        print(book, x.shape)
        weights[book] = (mu, sd)
        methods = {}
        for name, sl in [
            ("prob", slice(0, 4)),
            ("memory", slice(4, 13)),
            ("both", slice(0, 13)),
            ("full", slice(None)),
        ]:
            for seed in (37, 38, 39):
                model = fit(((x - mu) / sd)[:, sl], y, seed)
                weights[book, name, seed] = model.state_dict()
                methods[f"{name}{seed}"] = (model, sl)
        with torch.no_grad():
            for _, _, case, reviewer, z, g in te:
                masks = {
                    "raw": torch.ones_like(g, dtype=torch.bool),
                    "skip_second": z[:, 3] != torch.log(torch.tensor(2.0)),
                }
                for name, (model, sl) in methods.items():
                    masks[name] = model(((z - mu) / sd)[:, sl]) > 0
                for method, m in masks.items():
                    totals[book, case, reviewer, method] += torch.stack(
                        [m.sum(), (g[m] > 0).sum(), (g[m] < 0).sum(), g[m].sum().long()]
                    )
    torch.save(weights, ROOT / "gates.pt")

    def records(items):
        for (book, case, reviewer, method), v in sorted(items.items()):
            n, f, b, d = v.tolist()
            yield {
                "book": book,
                "case": case,
                "reviewer": reviewer,
                "method": method,
                "accepted": n,
                "fixed": f,
                "broken": b,
                "delta": d,
            }

    save(ROOT / "by_book.csv", list(records(totals)))
    agg = defaultdict(lambda: torch.zeros(4, dtype=torch.long))
    for (_, c, r, m), v in totals.items():
        agg["all", c, r, m] += v
    save(ROOT / "summary.csv", list(records(agg)))


if __name__ == "__main__":
    run()
