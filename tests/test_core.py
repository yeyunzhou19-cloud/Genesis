import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import torch

from genesis.models import GRU
from genesis.policies import GainGate, examples, route
from genesis.training import Config, train

torch.set_num_threads(1)


class Core(unittest.TestCase):
    def test_resume(self):
        cfg = Config(width=12, length=6, batch=4, steps=9, interval=3)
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
        m = GRU(20, 8)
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
