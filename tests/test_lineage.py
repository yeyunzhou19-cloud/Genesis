import csv
from pathlib import Path
import unittest
import torch
from genesis.lineage import select


class LineageTests(unittest.TestCase):
    def test_origins(self):
        v = torch.ones(2)
        reports = [
            (0, "a", v),
            (1, "a", v.clone()),
            (2, "b", v),
            (3, None, v),
            (4, "anchor", v),
        ]
        self.assertEqual(list(select(reports)), [0, 2])
        self.assertEqual(list(select(reports, {0: 0, 1: 1, 2: -1})), [1])
        with self.assertRaises(ValueError):
            select(reports + reports)

    def test_conflict_before_filter(self):
        reports = [(0, "a", torch.ones(2)), (1, "a", torch.zeros(2))]
        self.assertFalse(select(reports, {0: 1, 1: -1}))
        self.assertFalse(select(reports[::-1]))

    def test_replay(self):
        root = Path(__file__).resolve().parents[1] / "experiments"

        def read(stage):
            with (root / stage / "fragments.csv").open(encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    yield (r["book"], int(r["fragment"]), r["seed"]), r

        ref = {(k, r["mode"]): (r["known"], r["correct"]) for k, r in read("s31")}
        seen = set()
        for k, r in read("s32"):
            self.assertTrue(32 <= k[1] < 128)
            case, mode = r["case"], r["mode"]
            seen.add((k, case, mode))
            if mode == "anchor" or (case == "conflict" and mode != "id"):
                target = "r1"
            elif mode == "id" and case != "conflict":
                target = "support" if case == "clean" else "repeated_support"
            else:
                continue
            self.assertEqual((r["known"], r["correct"]), ref[k, target])
        self.assertEqual(len(seen), 4 * 96 * 3 * 5 * 4)
