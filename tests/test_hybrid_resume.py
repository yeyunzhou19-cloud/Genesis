import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

import torch

from genesis.registry import load_checkpoint
from genesis.training import Config, train


def identical(a, b):
    if isinstance(a, torch.Tensor):
        return torch.equal(a, b)
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(identical(a[k], b[k]) for k in a)
    if isinstance(a, (tuple, list)):
        return len(a) == len(b) and all(
            identical(x, y) for x, y in zip(a, b, strict=True)
        )
    return a == b


class HybridResume(unittest.TestCase):
    def test_resume_and_reject(self):
        torch.set_num_threads(1)
        text = "天地玄黄宇宙洪荒" * 50
        cfg = Config(
            model="transformer",
            width=16,
            heads=2,
            ffn=32,
            length=6,
            batch=4,
            steps=9,
            interval=3,
            dropout=0.2,
            shared_windows=True,
        )
        with TemporaryDirectory() as d:
            a, b = Path(d) / "a", Path(d) / "b"
            train(text, cfg, 42, a)
            train(text, cfg, 42, b, stop_at=5)
            for other, c in [
                (text + "甲", cfg),
                (text, replace(cfg, layers=3)),
                (text, replace(cfg, heads=4)),
            ]:
                with self.assertRaisesRegex(ValueError, "differs"):
                    train(other, c, 42, b, True)
            import shutil

            (b / "43").mkdir()
            shutil.copy(b / "42/last.pt", b / "43/last.pt")
            with self.assertRaisesRegex(ValueError, "differs"):
                train(text, cfg, 43, b, True)
            final = train(text, cfg, 42, b, True)
            restored, vocab = load_checkpoint(b / "42/last.pt")
            self.assertEqual(vocab, sorted(set(text)))
            self.assertTrue(identical(final.state_dict(), restored.state_dict()))
            best, _ = load_checkpoint(b / "42/best.pt")
            self.assertFalse(best.training)

            def load(root):
                return torch.load(root / "42/last.pt", weights_only=True)

            self.assertTrue(identical(load(a), load(b)))
            self.assertEqual(
                (a / "42/metrics.csv").read_bytes(), (b / "42/metrics.csv").read_bytes()
            )

    def test_legacy(self):
        torch.set_num_threads(1)
        text = "天地玄黄宇宙洪荒" * 50
        cfg = Config(width=12, length=6, batch=4, steps=5, interval=1)
        with TemporaryDirectory() as d:
            root = Path(d)
            ref = train(text, cfg, 42, root / "a")
            train(text, cfg, 42, root / "b", stop_at=4)
            path = root / "b/42/last.pt"
            old = torch.load(path, weights_only=True)
            for key in (
                "layers",
                "heads",
                "kv_heads",
                "ffn",
                "tick_policy",
                "shared_windows",
                "dropout",
            ):
                del old["signature"][0][key]
            torch.save(old, path)
            with self.assertRaisesRegex(ValueError, "differs"):
                train(text, replace(cfg, tick_policy="one"), 42, root / "b", True)
            actual = train(text, cfg, 42, root / "b", True)
            self.assertTrue(identical(actual.state_dict(), ref.state_dict()))
