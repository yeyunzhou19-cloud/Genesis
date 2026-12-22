import unittest
from collections import Counter

import torch

from experiments.s34.study import read
from experiments.s37.study import ROOT, fold
from genesis.context_gate import encode, gate


class ContextTests(unittest.TestCase):
    def test_features(self):
        p = torch.tensor([[0.6, 0.3, 0.1]])
        v = torch.tensor([[1.0, 3.0, 0.0]])
        z = encode(p, torch.ones(1, 2), [v, v, v], torch.tensor([0]), torch.tensor([1]))
        torch.testing.assert_close(z[0, :4], torch.tensor([0.6, 1.0, 0.3, 2.0]).log())
        torch.testing.assert_close(z[0, 4:6], torch.tensor([0.25, 0.75]))
        self.assertEqual(z.shape, (1, 15))

    def test_replay(self):
        rows = torch.load(ROOT / "edits.pt", weights_only=True)
        weights = torch.load(ROOT / "gates.pt", weights_only=True)
        old = Counter()
        actual = Counter()
        for book in weights:
            if not isinstance(book, int):
                continue
            tr, te = fold(rows, book)
            self.assertEqual(len({r[0] for r in tr}), 3)
            self.assertTrue(all(r[0] != book and r[1] == "train" for r in tr))
            self.assertTrue(all(r[:2] == (book, "test") for r in te))
            mu, sd = weights[book]
            net = gate(len(mu))
            net.load_state_dict(weights[book, "full", 37])
            for b, _, c, r, z, g in te:
                actual[str(b), c, str(r)] += int(g[net((z - mu) / sd) > 0].sum())
        for b, s, c, r, _, g in rows:
            if s == "train":
                old[str(b), c, str(r)] += int(g.sum())

        def expected(folder, name, field):
            return {
                (r["book"], r["case"], r[field]): int(r["delta"])
                for r in read(folder, "by_book.csv")
                if r["method"] == name
            }

        self.assertEqual(dict(old), expected(ROOT.parent / "s36", "raw", "seed"))
        self.assertEqual(dict(actual), expected(ROOT, "full37", "reviewer"))
