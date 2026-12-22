"""Replay frozen S37 gates before and after rank and probability matching."""

from collections import defaultdict
from pathlib import Path

import torch

from genesis.context_gate import gate
from genesis.evaluation import save
from genesis.pairing import pair

ROOT = Path(__file__).resolve().parent


@torch.no_grad()
def run():
    torch.set_num_threads(1)
    rows = torch.load(ROOT / "edits.pt", weights_only=True)
    weights = torch.load(ROOT.parent / "s37/gates.pt", weights_only=True)
    pairs = []
    balance = []
    totals = defaultdict(lambda: [0] * 4)
    for book, r in sorted({(row[0], row[2]) for row in rows}):
        mu, sd = weights[book]

        def group(label, book=book, r=r):
            items = [row for row in rows if row[:3] == (book, label, r)]
            return [torch.cat([v[k] for v in items]) for k in (3, 4, 5)]

        a, b = group("clean"), group("noise")
        links = pair(a[1], b[1], a[0], b[0])
        for i, j in links:
            pairs.append(
                {
                    "book": book,
                    "reviewer": r,
                    "clean": int(a[0][i]),
                    "noise": int(b[0][j]),
                    "rank": round(float(a[1][i, 3].exp())),
                    "gap": float((a[1][i, [0, 2]] - b[1][j, [0, 2]]).abs().max()),
                }
            )
        for side, (pos, z, g) in enumerate([a, b]):
            case = ("clean", "noise")[side]
            flags = {
                "raw": torch.ones_like(g, dtype=torch.bool),
                "skip_second": z[:, 3].exp().round() != 2,
            }
            for name, sl in [
                ("prob", slice(0, 4)),
                ("memory", slice(4, 13)),
                ("both", slice(0, 13)),
                ("full", slice(None)),
            ]:
                x = ((z - mu) / sd)[:, sl]
                for seed in (37, 38, 39):
                    model = gate(x.size(1))
                    model.load_state_dict(weights[book, name, seed])
                    flags[f"{name}{seed}"] = model.eval()(x) > 0
            for sample, idx in [
                ("all", torch.arange(len(pos))),
                ("paired", torch.tensor([p[side] for p in links], dtype=torch.long)),
            ]:
                t = z[idx, :4].exp()
                balance.append(
                    {
                        "book": book,
                        "reviewer": r,
                        "case": case,
                        "sample": sample,
                        "n": len(t),
                        "mean_rank": float(t[:, 3].mean()),
                        "mean_p": float(t[:, 2].mean()),
                        "mean_first_p": float(t[:, 0].mean()),
                    }
                )
                for method, mask in flags.items():
                    v = totals[sample, case, r, method]
                    accepted = g[idx][mask[idx]]
                    for k, n in enumerate(
                        [
                            len(idx),
                            len(accepted),
                            int((accepted > 0).sum()),
                            int((accepted < 0).sum()),
                        ]
                    ):
                        v[k] += n
    save(ROOT / "pairs.csv", pairs)
    save(ROOT / "balance.csv", balance)
    save(
        ROOT / "summary.csv",
        [
            {
                "sample": s,
                "case": c,
                "reviewer": r,
                "method": m,
                "n": n,
                "accepted": a,
                "fixed": f,
                "broken": b,
                "delta": f - b,
            }
            for (s, c, r, m), (n, a, f, b) in sorted(totals.items())
        ],
    )


if __name__ == "__main__":
    run()
