import unittest

from genesis.adaptive import Adaptive


class AdaptiveTests(unittest.TestCase):
    def test_causal_frozen_reference(self):
        d = Adaptive(2)
        self.assertFalse(d.step(0, 64))
        self.assertFalse(d.step(0, 64))
        self.assertFalse(d.step(64, 64))
        self.assertTrue(d.step(0, 0))
        self.assertTrue(d.step(0, 0))
        self.assertFalse(d.step(0, 0))
        self.assertEqual((d.matches, d.joint), (0, 128))

    def test_no_reference_or_stable_consensus(self):
        for n in [0, 64]:
            d = Adaptive(1)
            self.assertFalse(d.step(n, n))
            for _ in range(4):
                self.assertFalse(d.step(64, 64))
        with self.assertRaises(ValueError):
            d.step(2, 1)

    def test_s33_controls(self):
        from experiments.s34.study import ROOT, read, replay

        folder = ROOT.parent / "s33"
        for source in [folder, ROOT]:
            actual = replay(source)
            expected = {}
            for row in read(source, "fragments.csv"):
                if row["mode"] == "guard":
                    key = row["book"], row["case"], row["seed"]
                    expected[key] = (
                        expected.get(key, 0) + int(row["fixed"]) - int(row["broken"])
                    )
            self.assertEqual(
                expected,
                {
                    (r["book"], r["case"], r["seed"]): r["delta"]
                    for r in actual
                    if r["method"] == "fixed95"
                },
            )
