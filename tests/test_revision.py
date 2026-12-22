import unittest
import torch
from genesis.revision import propose, decide, network, train_policy


class RevisionTests(unittest.TestCase):
    def test_abstain(self):
        p = torch.tensor([[0.1, 0.5, 0.4], [0.1, 0.5, 0.4]])
        d, a, _ = propose(p, torch.tensor([[0.0, 0.0, 0.0], [5.0, 0.0, 0.0]]))
        self.assertTrue(torch.equal(d, a))

    def test_threshold(self):
        d = torch.tensor([1, 1, 1, 1])
        a = torch.tensor([2, 2, 2, 0])
        score = torch.tensor([-1.0, 0.0, 1.0, 1.0])
        self.assertEqual(decide(d, a, score).tolist(), [1, 1, 2, 1])

    def test_frozen_reward(self):
        torch.manual_seed(30)
        critic = network().requires_grad_(False)
        before = [p.clone() for p in critic.parameters()]
        train_policy(torch.rand(20, 6), critic)
        for p, q in zip(before, critic.parameters()):
            self.assertTrue(torch.equal(p, q))

    def test_vote_scaling(self):
        p = torch.tensor([[0.05, 0.50, 0.45]])
        votes = torch.tensor([[0.0, 0.0, 1.0]])
        d, a, x = propose(p, votes)
        _, b, z = propose(p, votes * 8)
        self.assertEqual(a.item(), 2)
        self.assertTrue(torch.equal(a, b))
        self.assertEqual((x != z).sum().item(), 1)

    def test_source_identity(self):
        from genesis.revision import source_votes

        p = torch.zeros(2, 3)
        a = torch.tensor([1, 2])
        b = torch.tensor([2, 2])
        votes = source_votes(p, [("x", a), ("x", a), ("x", b), ("y", a)])
        self.assertEqual(votes.tolist(), [[0.0, 1.0, 0.0], [0.0, 0.0, 2.0]])
