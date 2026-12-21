import unittest
import numpy as np
from evaluate import evaluate, summarize, tests, KINDS
from train20 import s, s19, torch, MODES, stream, F


class StudyTests(unittest.TestCase):
    def test_stream(self):
        lengths = []
        for mode in MODES:
            data = stream(mode)
            lengths.append((data[:, 1:] != -100).sum(1))
            self.assertEqual(int(lengths[-1].sum()), 6439616)
            self.assertTrue((data[:, 0] >= 0).all())
        self.assertTrue(torch.equal(*lengths))

    def test_evaluation(self):
        book, batch = next(tests())
        self.assertNotIn(book, s.TRAIN)
        for kind in KINDS:
            model = s.model(kind).eval()
            rows = list(evaluate(model, batch[:17]))
            result = s.measure(model, batch[:17])
            known, correct, han, hits, bits = map(sum, zip(*rows))
            self.assertEqual((known, correct, han, hits), tuple(
                result[k] for k in ('known', 'correct', 'han', 'han_correct')))
            self.assertAlmostEqual(bits / known, result['bpc'], places=4)

    def test_padding(self):
        for kind in KINDS:
            model = s.model(kind).eval()
            x = torch.tensor([[2, 4, 0, 0]])
            y = torch.tensor([4, 0, -100, -100])
            with torch.no_grad():
                full = F.cross_entropy(model(x)[0], y, ignore_index=-100)
                short = F.cross_entropy(model(x[:, :2])[0], y[:2])
                torch.testing.assert_close(full, short)

    def test_pairing(self):
        groups = {(book, mode): np.tile([60, 10, 50, 5, 360], (128, 1))
                  for book in s19.TEST for mode in MODES}
        rows = list(summarize('ctm', 20000, groups))
        self.assertEqual(len(rows), 9)
        for row in rows:
            self.assertEqual((row['low'], row['delta'], row['high']), (0, 0, 0))


if __name__ == '__main__':
    unittest.main()
