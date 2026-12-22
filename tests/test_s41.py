import unittest

import torch

from experiments.s41.optional import optional
from experiments.s41.study import ROOT, branch
from experiments.s41.summarize import read
from genesis.models import CTM
from genesis.policies import GainGate, route


class RoutingTests(unittest.TestCase):
    @torch.no_grad()
    def test_replay_and_causality(self):
        torch.manual_seed(41)
        net = CTM(24, 16).eval()
        gate = GainGate(16)
        x = torch.randint(24, (3, 12))
        altered = x.clone()
        altered[:, 6:] = 0
        for fn in (route, optional):
            z, t = fn(net, x, gate, 6)
            z2, t2 = fn(net, altered, gate, 6)
            torch.testing.assert_close(z, net(x, t), atol=0.0001, rtol=0.0001)
            torch.testing.assert_close(t[:, :6], t2[:, :6])
            torch.testing.assert_close(z[:, :6], z2[:, :6])
        torch.testing.assert_close(branch(net, x, torch.ones_like(x)), net(x))
        ticks = torch.ones_like(x)
        ticks[:, 0] = 2
        torch.testing.assert_close(branch(net, x, ticks)[:, 1:], net(x)[:, 1:])

    def test_schedules(self):
        seen = {}
        for r in read(ROOT / "fragments.csv") + read(ROOT / "optional.csv"):
            key = r["book"], r["fragment"]
            m = r["mode"]
            t = r["ticks"]
            self.assertEqual(len(t), 64)
            self.assertTrue(set(t) <= {"1", "2"})
            if m == "optional":
                self.assertLessEqual(t.count("2"), 32)
            else:
                self.assertEqual(t.count("2"), {"one": 0, "two": 64}.get(m, 32))
            if m == "gate":
                seen[key] = t
            if m == "branch":
                self.assertEqual(t, seen[key])
        self.assertEqual(len(seen), 256)
