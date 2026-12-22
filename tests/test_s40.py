import unittest

import torch

from experiments.s40.evaluate import load
from experiments.s40.verify import verify


class FullPassTests(unittest.TestCase):
    def test_budget_and_paired_results(self):
        verify()

    def test_archives(self):
        for step in (250, 1258):
            net = load("ctm", step)
            self.assertEqual(sum(p.numel() for p in net.parameters()), 10017324)
            with torch.inference_mode():
                self.assertTrue(torch.isfinite(net(torch.tensor([[2, 1, 3]]))).all())
