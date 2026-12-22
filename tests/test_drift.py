import unittest

from genesis.drift import Agreement


class DriftTests(unittest.TestCase):
    def test_causal_and_expiry(self):
        d = Agreement()
        self.assertFalse(d.step(64, 64))
        self.assertTrue(d.step(0, 0))
        self.assertTrue(d.step(0, 0))
        self.assertFalse(d.step(64, 64))

    def test_minimum_and_threshold(self):
        d = Agreement()
        self.assertFalse(d.step(19, 20))
        self.assertFalse(d.step(19, 20))
        self.assertTrue(d.step(18, 20))
        self.assertFalse(d.step(20, 20))
        with self.assertRaises(ValueError):
            d.step(3, 2)

    def test_replay(self):
        import csv
        from pathlib import Path

        root = Path(__file__).resolve().parents[1] / "experiments"

        def rows(stage):
            with (root / stage / "fragments.csv").open(encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    if r["case"] in ("clean", "switch") and r["mode"] == "id":
                        yield (
                            (r["book"], r["fragment"], r["seed"], r["case"]),
                            r["correct"],
                        )

        self.assertEqual(dict(rows("s32")), dict(rows("s33")))
