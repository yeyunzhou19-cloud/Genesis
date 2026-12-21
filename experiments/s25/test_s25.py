import csv
import unittest
from policy import ROOT, old, s, torch, ev, FULL, run, calibrate, POLICIES, variable


class Tests(unittest.TestCase):
    @torch.no_grad()
    def test_causal(self):
        x = next(ev.tests())[1][:3,:-1]
        changed = x.clone()
        changed[:, 29:] = (x[:, 29:]+1) % s.V
        for kind in ev.KINDS:
            model = old.load(kind, FULL, 's24')
            for mode, table in calibrate(model).items():
                y, a, _ = run(model, x, mode, table)
                z, b, _ = run(model, changed, mode, table)
                torch.testing.assert_close(a[:, :29], b[:, :29])
                torch.testing.assert_close(y[:, :29], z[:, :29])
                torch.testing.assert_close(variable(model, x, a), y, atol=1e-4, rtol=1e-4)

    def test_forced_actions(self):
        model = old.load('gru', FULL, 's24')
        x = s.fragments(s.VAL, 2)[:, :-1]
        for high in (True, False):
            table = calibrate(model)['entropy']
            table[torch.isfinite(table)] = 1e6 if high else -1e6
            _, a, _ = run(model, x, 'entropy', table)
            self.assertTrue((a[:, :32] == (1 if high else 2)).all())
            self.assertTrue((a[:, 32:] == (2 if high else 1)).all())

    def test_archive(self):
        with (ROOT/'fragments.csv').open() as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 2560)
        for row in rows:
            self.assertEqual(row['actions'].count('2'), 32)
            self.assertEqual(row['actions'].count('1'), 32)
        with (ROOT/'pooled.csv').open() as f:
            summary = list(csv.DictReader(f))
        self.assertEqual(len(summary), 10)
        for r in summary:
            group = [v for v in rows if (v['kind'], v['mode']) == (r['kind'], r['mode'])]
            self.assertEqual(len(group), 256)
            self.assertEqual(sum(int(v['hits']) for v in group), int(r['hits']))
            self.assertEqual(sum(int(v['han']) for v in group), 12955)
            self.assertAlmostEqual(float(r['bpc']), sum(float(v['bits']) for v in group) /
                                   sum(int(v['known']) for v in group), places=5)
