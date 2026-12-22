import unittest
import torch
from genesis.review import review, corroborate


def positive(x):
    return x.new_ones(len(x))


class Review(unittest.TestCase):
    def setUp(self):
        self.p = torch.tensor([[0.1, 0.5, 0.4]])
        self.empty = torch.zeros_like(self.p)
        self.vote = torch.tensor([[0.0, 0.0, 1.0]])

    def test_consecutive_is_not_independent(self):
        reports = [(0, self.empty), (1, self.vote), (2, self.empty)]
        outputs = review(self.p, reports, positive)
        self.assertEqual(outputs[1][1].item(), 1)
        self.assertEqual(outputs[2][1].item(), 2)
        self.assertEqual(corroborate(self.p, reports, positive).item(), 1)

    def test_duplicate(self):
        reports = [(0, self.empty), (1, self.vote), (1, self.vote)]
        self.assertEqual(len(review(self.p, reports, positive)), 2)
        self.assertEqual(corroborate(self.p, reports, positive).item(), 1)
        reports.append((2, self.vote))
        self.assertEqual(corroborate(self.p, reports, positive).item(), 2)

    def test_no_self_feedback(self):
        reports = [(0, self.vote), (1, torch.tensor([[0.0, 2.0, 0.0]]))]
        before = self.p.clone()
        a = review(self.p, reports, positive)
        b = review(self.p, list(reversed(reports)), positive)
        self.assertTrue(torch.equal(a[-1][0], b[-1][0]))
        self.assertTrue(torch.equal(self.p, before))

    def test_invalid(self):
        for votes in (-self.vote, self.vote * float("nan")):
            with self.assertRaises(ValueError):
                review(self.p, [(0, votes)], positive)
