import unittest
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import patch

import torch
from torch.nn import functional as F

from genesis.registry import build_model
from genesis.training import Config


class TransformerTests(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(1)
        torch.manual_seed(42)
        self.c = Config(
            model="transformer",
            length=8,
            width=32,
            layers=2,
            heads=4,
            ffn=48,
            dropout=0.2,
        )
        self.x = torch.randint(19, (2, 8))
        self.m = build_model(self.c, 19).eval()

    def test_prefix_and_gqa(self):
        for kv in (1, 2, 4):
            m = build_model(replace(self.c, kv_heads=kv), 19).eval()
            p = m(self.x)
            self.assertEqual(p.shape, (2, 8, 19))
            for t in range(1, 9):
                torch.testing.assert_close(
                    m(self.x[:, :t])[:, -1], p[:, t - 1], atol=1e-5, rtol=1e-4
                )
            other = self.x.clone()
            other[:, 3:] = (other[:, 3:] + 1) % 19
            torch.testing.assert_close(m(other)[:, :3], p[:, :3], atol=1e-5, rtol=1e-4)
            torch.testing.assert_close(m(self.x), p, rtol=0, atol=0)

    def test_reference_attention(self):
        def reference(q, k, v, is_causal, dropout_p):
            self.assertTrue(is_causal)
            self.assertEqual(dropout_p, 0)
            scores = q @ k.transpose(-1, -2) / q.size(-1) ** 0.5
            mask = torch.ones_like(scores, dtype=torch.bool).triu(1)
            return scores.masked_fill(mask, -torch.inf).softmax(-1) @ v

        p = self.m(self.x)
        with patch.object(F, "scaled_dot_product_attention", reference):
            torch.testing.assert_close(self.m(self.x), p, atol=1e-5, rtol=1e-4)

    def test_ticks(self):
        ones = torch.ones_like(self.x)
        torch.testing.assert_close(self.m(self.x), self.m(self.x, ones))
        for bad in (ones * 2, ones * 0, ones[:, :3], ones.float(), ones.to("meta"), 2):
            with self.assertRaises(ValueError):
                self.m(self.x, bad)

    def test_validation(self):
        for value in (self.x.float(), self.x[:, :0], self.x[0], self.x.repeat(1, 2)):
            with self.assertRaises(ValueError):
                self.m(value)
        for kw in (
            {"heads": 3},
            {"width": 28},
            {"kv_heads": 3},
            {"dropout": 1.0},
            {"tick_policy": "random"},
            {"layers": 0},
            {"model": "oops"},
        ):
            with self.assertRaises(ValueError):
                replace(self.c, **kw)
        with self.assertRaises(ValueError):
            build_model(SimpleNamespace(model="unknown"), 19)

    def test_sharing_and_update(self):
        self.assertIs(self.m.emb.weight, self.m.head.weight)
        before = self.m.emb.weight.detach().clone()
        opt = torch.optim.AdamW(self.m.parameters())
        F.cross_entropy(
            self.m(self.x[:, :-1]).transpose(1, 2), self.x[:, 1:]
        ).backward()
        for p in self.m.parameters():
            self.assertTrue(torch.isfinite(p.grad).all())
        opt.step()
        self.assertFalse(torch.equal(before, self.m.emb.weight))
        self.assertEqual(
            self.m.parameter_count(), sum(p.numel() for p in self.m.parameters())
        )

    def test_generate(self):
        seq = self.x
        for _ in range(3):
            seq = torch.cat(
                (seq, self.m(seq[:, -8:])[:, -1].argmax(-1, keepdim=True)), 1
            )
        self.m.train()
        self.assertTrue(torch.equal(self.m.generate(self.x, 3), seq))
        self.assertTrue(self.m.training)

    def test_single_step_training(self):
        from tempfile import TemporaryDirectory

        from genesis.training import train

        for name, policy, want in (
            ("transformer", "auto", False),
            ("gru", "one", False),
            ("gru", "auto", True),
            ("gru", "random", True),
        ):
            c = replace(self.c, model=name, tick_policy=policy, batch=2, steps=1)
            with (
                TemporaryDirectory() as d,
                patch("genesis.training.torch.randint", wraps=torch.randint) as randint,
            ):
                train("天地玄黄" * 100, c, 42, d)
                self.assertEqual(
                    any(call.args[:2] == (1, 3) for call in randint.call_args_list),
                    want,
                )
