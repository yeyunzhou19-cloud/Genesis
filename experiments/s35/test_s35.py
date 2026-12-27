"""S35 checks that do not need trained weights or the corpus."""

import unittest

import torch

from .common import ARCHIVED, BATCH, L, PARAMS, WIDTH_BIG, WIDTH_SMALL, is_han
from .train import stream


class S35Tests(unittest.TestCase):
    def test_stream_covers_each_target_once_within_books(self):
        docs = {1: "abcd" * 40, 2: "efg" * 30 + "h"}
        vocab = ["<unk>"] + sorted(set("".join(docs.values())))
        data, digest, targets = stream(docs, vocab, 42042)
        self.assertEqual(targets, sum(len(d) - 1 for d in docs.values()))
        self.assertEqual(data.shape[1], L + 1)
        again, digest2, _ = stream(docs, vocab, 42042)
        self.assertEqual(digest, digest2)
        self.assertTrue(torch.equal(data, again))

    def test_unknown_characters_map_to_zero(self):
        docs = {1: "abcz" * 20}
        vocab = ["<unk>", "a", "b", "c"]
        data, _, _ = stream(docs, vocab, 1)
        self.assertTrue((data[data != -100] == 0).any())

    def test_parameter_counts(self):
        try:
            from genesis.models import CTM
            sizes = {w: sum(p.numel() for p in CTM(width=w).parameters())
                     for w in (WIDTH_SMALL, WIDTH_BIG)}
        except ImportError:
            self.skipTest("CTM upstream not on PYTHONPATH")
        self.assertEqual(sizes, PARAMS)

    def test_archived_keys(self):
        self.assertIn("s24_mixed_full", ARCHIVED)
        self.assertIn("s21_once_full_seed43", ARCHIVED)
        self.assertTrue(is_han("汉"))
        self.assertFalse(is_han("，"))


if __name__ == "__main__":
    unittest.main()
