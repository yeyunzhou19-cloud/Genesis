import unittest
from train23 import schedule, update, torch, s, ev, forward
from evaluate23 import variable, predict


class MixedTests(unittest.TestCase):
    def test_balance(self):
        ticks = list(schedule(1258))
        self.assertEqual(ticks, list(schedule(1258)))
        self.assertEqual(ticks.count(2), 629)
        self.assertTrue(all(a+b == 3 for a, b in zip(ticks[::2], ticks[1::2])))

    @torch.no_grad()
    def test_constant_and_prefix(self):
        x = torch.tensor([[1, 2, 3, 0, 4], [4, 0, 3, 2, 1]])
        for kind in ev.KINDS:
            model = s.model(kind).eval()
            for n in (1, 2):
                torch.testing.assert_close(variable(model, x, [n]*5), forward(model, x, n))
            for mode in ('alt12', 'alt21'):
                logits = predict(model, x, mode)
                torch.testing.assert_close(logits[:, :3], predict(model, x[:, :3], mode))
                first = 1 if mode == 'alt12' else 2
                torch.testing.assert_close(logits[:, :1], forward(model, x[:, :1], first))

    def test_shared_updates(self):
        batch = torch.tensor([[1, 2, 3], [3, 0, -100]])
        for kind in ev.KINDS:
            model = s.model(kind)
            opt = torch.optim.AdamW(model.parameters(), lr=.001)
            for ticks in (1, 2):
                update(model, opt, batch, ticks)
                self.assertGreater(model.emb.weight.grad.norm().item(), 0)
                self.assertEqual(opt.state[model.emb.weight]['step'].item(), ticks)
