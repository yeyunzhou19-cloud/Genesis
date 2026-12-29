import itertools
import json
from pathlib import Path
import unittest
import stability as s
from summary import paired

np = s.np
rows = json.loads(Path(__file__).with_name('results.json').read_text())['rows']


class Stability(unittest.TestCase):
    def test_disjoint(self):
        sets = s.datasets()
        parts = [a for group in sets.values() for a in group]
        self.assertEqual([len(x) for x in parts],[65536,1024,1024]*3)
        ids = np.ravel_multi_index(np.vstack(parts).T,(8,)*8)
        self.assertEqual(len(ids),len(np.unique(ids)))

    def test_adam(self):
        p = s.g.init(43,2)
        q = s.g.expand_copy(p)
        pool = s.c.split()[0]
        s.g.train(p,s.c.batches(pool,259,20,4))
        s.train(q,s.c.batches(pool,259,20,4),.003)
        for k in p:
            np.testing.assert_array_equal(p[k],q[k])

    def test_design(self):
        self.assertEqual(len(rows),72)
        self.assertEqual({(r['split'],r['init'],r['pre'],r['later'],r['lr']) for r in rows},
                         set(itertools.product(s.SPLITS,s.SEEDS,s.SEEDS,s.SEEDS,s.RATES)))
        for r in rows:
            self.assertEqual((r['new']+r['old'])/2,r['balanced'])
            self.assertTrue(0<=r['old']<=1 and 0<=r['new']<=1)

    def test_reproduction(self):
        prior = json.loads((s.ROOT/'cpu-03/results.json').read_text())['runs']
        for seed in s.SEEDS:
            r = next(x for x in rows if x['split']=='original' and x['lr']==.003
                     and x['init']==x['pre']==x['later']==seed)
            a = next(a for x in prior if x['seed']==seed for a in x['arms']
                     if a['depth']==2 and a['steps']==1498)
            self.assertEqual(a['validation'],{k:r[k] for k in ('old','new','balanced')})

    def test_pairing(self):
        a = [r for r in rows if r['split']!='original']
        for k,ref,v,n in [('init',43,59,24),('pre',43,59,24),('later',43,59,24),
                          ('lr',.003,.0015,16),('lr',.003,.006,16)]:
            result = paired(a,k,ref,v)
            self.assertEqual(sum(result[1:]),n)
            self.assertEqual(result[0],-paired(a,k,v,ref)[0])

    def test_extra(self):
        extra = json.loads(Path(__file__).with_name('extra.json').read_text())
        self.assertEqual(len(extra),24)
        self.assertEqual({(r['split'],r['init']) for r in extra},
                         set(itertools.product(s.SPLITS[1:],range(101,113))))
        for r in extra:
            self.assertEqual((r['new']+r['old'])/2,r['balanced'])
