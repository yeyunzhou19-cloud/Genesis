import unittest

from study21 import forward, ev, s, torch, TICKS, SEED


class InferenceTests(unittest.TestCase):
    @torch.no_grad()
    def test_one_and_causality(self):
        x = torch.tensor([[1, 2, 3, 0], [0, 3, 2, 1]])
        for kind in ev.KINDS:
            model = s.model(kind).eval()
            torch.testing.assert_close(forward(model, x, 1), model(x))
            for n in TICKS:
                out = forward(model, x, n)
                self.assertEqual(tuple(out.shape), (2, 4, s.V))
                torch.testing.assert_close(out[:, :2], forward(model, x[:, :2], n))

    @torch.no_grad()
    def test_gru_against_loop(self):
        model = s.model('gru').eval()
        x = torch.tensor([[1, 0, 3], [3, 2, 1]])
        for n in TICKS:
            state, outputs = None, []
            for emb in model.emb(x).split(1, dim=1):
                out, state = model.core(emb, state)
                for _ in range(n-1):
                    out, state = model.core(torch.zeros_like(emb), state)
                outputs.append(out)
            torch.testing.assert_close(forward(model, x, n), model.head(torch.cat(outputs, dim=1)))

    def test_initialization(self):
        old = s.SEED
        try:
            for kind in ev.KINDS:
                s.SEED = 42
                original = s.model(kind)
                s.SEED = SEED
                first, second = s.model(kind), s.model(kind)
                self.assertFalse(torch.equal(first.emb.weight, original.emb.weight))
                for key, tensor in first.state_dict().items():
                    self.assertTrue(torch.equal(tensor, second.state_dict()[key]))
        finally:
            s.SEED = old
