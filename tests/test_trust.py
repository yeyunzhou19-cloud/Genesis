import unittest

import torch

from experiments.s35.study import ROOT, data, fold, read, tensors
from genesis.trust import features, network


class TrustTests(unittest.TestCase):
    def test_history(self):
        h = [(0, 0)] * 32
        self.assertEqual(features(h), [0] * 6)
        self.assertEqual(features([*h, (32, 64)]), [0.5, 0.5, 0.5, 1, 0.5, 0.5])
        with self.assertRaises(ValueError):
            features(h[:-1])

    def test_folds_and_replay(self):
        train, test = data("s33"), data("s34")
        weights = torch.load(ROOT / "trust.pt", weights_only=True, map_location="cpu")
        expected = {
            (r["book"], r["case"], int(r["reviewer"])): int(r["delta"])
            for r in read(ROOT, "by_book.csv")
            if r["method"] == "mlp35"
        }
        self.assertEqual(len(weights), 24)
        net = network()
        for book in {r[0] for r in test}:
            tr, te = fold(train, test, book)
            self.assertEqual(len({r[0] for r in tr}), 3)
            self.assertNotIn(book, {r[0] for r in tr})
            self.assertNotIn("half", {r[1] for r in tr})
            self.assertEqual({r[0] for r in te}, {book})
            net.load_state_dict(weights[book, "mlp", 35])
            x, _ = tensors(te)
            for (b, c, _, s, _, f, l), keep in zip(
                te, (net(x) > 0).tolist(), strict=True
            ):
                if keep:
                    expected[b, c, s] -= f - l
        self.assertEqual(set(expected.values()), {0})
