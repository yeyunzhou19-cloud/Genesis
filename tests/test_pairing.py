import unittest
from collections import defaultdict

import torch

from experiments.s34.study import read
from experiments.s38.study import ROOT
from genesis.pairing import pair


class PairingTests(unittest.TestCase):
    def test_constraints(self):
        a = torch.tensor([[-1.0, 0.0, -2.0, 1.0]])
        b = a.repeat(6, 1)
        b[:4] += torch.eye(4) * 0.2
        b[5, 2] += 0.05
        self.assertEqual(pair(a, b, torch.tensor([4]), torch.arange(6)), [(0, 5)])
        self.assertEqual(pair(a, b[:0], torch.tensor([4]), torch.arange(0)), [])

    def test_saved_pairs(self):
        rows = torch.load(ROOT / "edits.pt", weights_only=True)
        features = {}
        for book, c, r, pos, x, _ in rows:
            for i, z in zip(pos.tolist(), x[:, :4], strict=True):
                features[str(book), str(r), c, str(i)] = z
        seen = defaultdict(set)
        for row in read(ROOT, "pairs.csv"):
            k = row["book"], row["reviewer"]
            a, b = [features[*k, c, row[c]] for c in ("clean", "noise")]
            self.assertTrue(torch.equal(a[1::2], b[1::2]))
            self.assertLessEqual(float((a[::2] - b[::2]).abs().max()), 0.1)
            for c in ("clean", "noise"):
                self.assertNotIn(row[c], seen[k])
                seen[k].add(row[c])
        self.assertEqual(len(seen), 12)
