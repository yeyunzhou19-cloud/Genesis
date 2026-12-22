import unittest
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory

import torch

from genesis.models import CTM, GRU
from genesis.policies import GainGate, examples, route
from genesis.training import Config, train

torch.set_num_threads(1)


class Core(unittest.TestCase):
    architecture = "gru"
    factory = GRU

    def test_resume(self):
        cfg = Config(
            model=self.architecture, width=12, length=6, batch=4, steps=9, interval=3
        )
        text = "天地玄黄宇宙洪荒" * 50
        with TemporaryDirectory() as d:
            a, b = Path(d) / "a", Path(d) / "b"
            ref = train(text, cfg, 42, a)
            train(text, cfg, 42, b, stop_at=5)
            with self.assertRaises(ValueError):
                train(text + "甲", cfg, 42, b, True)
            model = train(text, cfg, 42, b, True)
            for k, v in ref.state_dict().items():
                self.assertTrue(torch.equal(v, model.state_dict()[k]))
            self.assertEqual(
                (a / "42/metrics.csv").read_bytes(), (b / "42/metrics.csv").read_bytes()
            )

    @torch.no_grad()
    def test_gate(self):
        m = self.factory(20, 8)
        g = GainGate(8)
        x = torch.randint(20, (4, 12))
        h, y = examples(m, x, x)
        self.assertEqual(g(h).shape, y.shape)
        seen = []
        hook = m.head.register_forward_hook(
            lambda _, args, out: seen.append(out.numel())
        )
        p, a = route(m, x, g, 6)
        hook.remove()
        self.assertEqual(seen, [4 * 12 * 20])
        self.assertTrue((a.sum(1) == 18).all())
        torch.testing.assert_close(p, m(x, a))
        x[:, 6:] = 0
        q, b = route(m, x, g, 6)
        torch.testing.assert_close(p[:, :6], q[:, :6])
        torch.testing.assert_close(a[:, :6], b[:, :6])

    def test_memory_roundtrip(self):
        from genesis.memory import Memory

        m = Memory(4)
        m.write([1, 2], 4)
        self.assertEqual(Memory.restore(m.dump()).read([1, 2]), {4: 1})

    def test_readout(self):
        from genesis.memory import Memory, blend

        mem = Memory(2)
        mem.write([1, 2], 3)
        x = torch.tensor([[1, 2, 4]])
        p = torch.zeros(1, 3, 5)
        out = blend(p, x, mem)
        torch.testing.assert_close(out.sum(2), torch.ones(1, 3))
        self.assertAlmostEqual(out[0, 1, 3].item(), 0.48)
        torch.testing.assert_close(out[:, 0], p[:, 0].softmax(-1))


@unittest.skipUnless(importlib.util.find_spec("models"), "requires verified S3 cells")
class CTMCore(Core):
    architecture = "ctm"
    factory = CTM
