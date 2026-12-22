import csv
import unittest

import torch

from experiments.s39.summarize import ROOT, aggregate
from experiments.s39.train import CONFIG


class ScalingTests(unittest.TestCase):
    def test_architectures(self):
        with (ROOT / "summary.csv").open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        counts = []
        for cls, width in CONFIG:
            model = cls(width=width)
            n = sum(p.numel() for p in model.parameters())
            counts.append(n)
            self.assertEqual(
                {
                    int(r["params"])
                    for r in rows
                    if r["model"] == cls.__name__ and int(r["width"]) == width
                },
                {n},
            )
            with torch.no_grad():
                x = torch.tensor([[1, 2, 3, 4]])
                y = model(x)
                x[0, -1] = 5
                torch.testing.assert_close(y[:, :3], model(x)[:, :3])
        for a, b in (counts[:2], counts[2:]):
            self.assertLess(abs(a / b - 1), 0.01)

    def test_budget_and_scores(self):
        rows = aggregate()
        with (ROOT / "summary.csv").open(encoding="utf-8") as f:
            self.assertEqual(
                [{k: str(v) for k, v in r.items()} for r in rows],
                list(csv.DictReader(f)),
            )
        self.assertEqual(
            {int(r["targets"]) for r in rows if r["step"] == "96"}, {46762}
        )
        self.assertEqual({r["seed"] for r in rows}, {"39", "40"})
