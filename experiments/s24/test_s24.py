import unittest
from train24 import ev, s, torch, prev, variable, schedule


class MixedTests(unittest.TestCase):
    def test_exact_budget(self):
        lengths = torch.tensor([1, 2, 15, 64, 64, 64])
        for extra in (0, 101, int(lengths.sum())):
            ticks = schedule(lengths, extra, torch.Generator().manual_seed(24))
            self.assertEqual(int(ticks.sum()), int(lengths.sum())+extra)
            self.assertTrue(torch.equal(ticks > 0, torch.arange(64)[None, :] < lengths[:, None]))
            self.assertLessEqual(int(ticks.max()), 2)

    def test_batched_gradients(self):
        x = torch.tensor([[0, 3, 2, 4], [2, 1, 0, -100]])
        ticks = torch.tensor([[1, 2, 2, 1], [2, 1, 2, 0]])
        for kind in ev.KINDS:
            model = s.model(kind)
            out = variable(model, x, ticks)[ticks > 0]
            out.square().mean().backward()
            grads = {k: p.grad.clone() for k,p in model.named_parameters() if p.grad is not None}
            model.zero_grad(set_to_none=True)
            expected = torch.cat([prev.variable(model, row[None, n>0], n[n>0].tolist())[0]
                                  for row, n in zip(x, ticks)])
            torch.testing.assert_close(out, expected, atol=1e-5, rtol=1e-4)
            expected.square().mean().backward()
            for key, p in model.named_parameters():
                if key in grads:
                    torch.testing.assert_close(grads[key], p.grad, atol=1e-5, rtol=1e-4)

    @torch.no_grad()
    def test_prefix(self):
        x = torch.tensor([[3, 2, 4], [2, 0, 1]])
        ticks = torch.tensor([[1, 2, 2], [2, 1, 1]])
        for kind in ev.KINDS:
            model = s.model(kind)
            torch.testing.assert_close(variable(model, x, ticks)[:, :2],
                                       variable(model, x[:, :2], ticks[:, :2]))
