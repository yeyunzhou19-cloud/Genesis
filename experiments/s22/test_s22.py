import copy
import unittest

from train22 import prefix, update, forward, torch, s, ev, FULL, HALF
from evaluate22 import ARMS, references


class TrainingTests(unittest.TestCase):
    def test_partial_batch(self):
        x = torch.tensor([[8, 0, -100, -100], [0, 1, 2, 3], [4, 0, 6, 7]])
        original = x.clone()
        for count in range(1, 8):
            y = prefix(x, count)[:, 1:]
            expected = x[:, 1:]
            torch.testing.assert_close(y[y != -100], expected[expected != -100][:count])
        torch.testing.assert_close(x, original)
        for count in (0, 8):
            with self.assertRaises(ValueError):
                prefix(x, count)

    def test_gradients_and_branch(self):
        batch = torch.tensor([[1, 2, 3, 4], [2, 3, 1, -100]])
        for kind in ev.KINDS:
            model = s.model(kind)
            opt = torch.optim.AdamW(model.parameters(), lr=.001)
            update(model, opt, batch)
            self.assertGreater(model.emb.weight.grad.abs().sum().item(), 0)
            state = copy.deepcopy(model.state_dict())
            branch, optimizer = copy.deepcopy((model, opt))
            update(branch, optimizer, prefix(batch, 4))
            self.assertFalse(torch.equal(branch.emb.weight, model.emb.weight))
            self.assertEqual(opt.state[model.emb.weight]['step'].item(), 1)
            self.assertEqual(optimizer.state[branch.emb.weight]['step'].item(), 2)
            for key, w in model.state_dict().items():
                torch.testing.assert_close(w, state[key], rtol=0, atol=0)

    def test_budgets(self):
        self.assertEqual(HALF*2, FULL)
        self.assertEqual(ARMS['half'][0]*ARMS['half'][1], ARMS['single'][1])
        self.assertEqual(ARMS['double'][1], ARMS['single'][1])
        self.assertEqual(len(dict(references())), 2*3*256)


if __name__ == '__main__':
    unittest.main()
