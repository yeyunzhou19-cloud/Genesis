import unittest

import torch

from experiments.s34.study import read
from experiments.s36.study import ROOT, evaluate
from genesis.matched import variants


class MatchedTests(unittest.TestCase):
    def test_position_controls(self):
        g = torch.Generator().manual_seed(36)
        p = torch.rand(512, 8, generator=g)
        a, b = torch.randint(0, 5, (2, 512, 8), generator=g)
        a[0] = 0
        b[1] = 1

        def masks(x, y):
            def unique(t):
                v = t.topk(2, 1).values
                return v[:, 0] > v[:, 1]

            joint = unique(x) & unique(y)
            return joint, joint & (x.argmax(1) == y.argmax(1))

        joint, same = masks(a, b)
        for case, x, y in variants(p, a, b):
            for old, new in [(a, x), (b, y)]:
                self.assertTrue(torch.equal(old.sort().values, new.sort().values))
                tied = old.topk(2, 1).values
                idx = tied[:, 0] == tied[:, 1]
                self.assertTrue(torch.equal(old[idx], new[idx]))
            j, m = masks(x, y)
            self.assertTrue(torch.equal(j, joint))
            self.assertTrue(torch.equal(m, joint if case == "copy" else same))

    def test_replay(self):
        rows = evaluate()
        self.assertEqual(len(rows), 4 * 3 * 3 * 8)
        self.assertEqual(
            [{k: str(v) for k, v in r.items()} for r in rows],
            list(read(ROOT, "by_book.csv")),
        )
