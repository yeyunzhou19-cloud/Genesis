from pathlib import Path
import json
import unittest
import capacity as c

np = c.np


class Capacity(unittest.TestCase):
    def test_lookup(self):
        # Cover both first decisions and all four possible target indices.
        for branch in (0,1):
            for side in (0,1):
                x = np.tile([branch,1-branch,side,1-side,4,5,6,7],(4,1))
                _,y = c.encode(x,np.arange(4))
                np.testing.assert_array_equal(y,[branch,1-branch,
                    (4+side if branch==0 else 7-side),
                    (7-side if branch==0 else 4+side)])

    def test_no_overlap(self):
        arrays = c.split()
        self.assertEqual([len(x) for x in arrays],[65536,1024,1024])
        codes = np.ravel_multi_index(np.vstack(arrays).T,(8,)*8)
        self.assertEqual(len(np.unique(codes)),len(codes))

    def test_budget_and_replay(self):
        self.assertLess(abs(c.MATCH*c.g.cost(2)/(1000*c.g.cost(3))-1),.001)
        self.assertEqual(c.LONG,2*c.MATCH)
        x,_ = next(c.batches(c.split()[0],217,1,4))
        self.assertEqual((x[:,-1]<10).sum(),4)

    def test_archive_and_cross(self):
        def read(name):
            return json.loads(Path(__file__).with_name(name).read_text())
        runs = read('results.json')['runs']
        cross = read('cross.json')
        self.assertEqual([r['seed'] for r in runs],list(c.g.SEEDS))
        self.assertEqual(len(cross),len(runs))
        for r,row in zip(runs,cross):
            self.assertEqual(r['drift'],0)
            self.assertEqual([a['stream'] for a in row],list(c.g.SEEDS))
            self.assertTrue(all(a['parent']==r['seed'] for a in row))
            self.assertEqual([(a['depth'],a['steps']) for a in r['arms']],
                             [(2,n) for n in c.PARENT_CHECKS]+[(3,n) for n in c.CHILD_CHECKS])
            for a in r['arms']:
                self.assertEqual('test' in a,a['steps'] in (1000,c.MATCH,c.LONG))
                self.assertEqual(a['macs'],a['steps']*32*c.g.cost(a['depth']))
                for field in ('validation','test'):
                    if field in a:
                        s = a[field]
                        self.assertEqual(s['balanced'],(s['old']+s['new'])/2)
                if a['steps']==c.MATCH:
                    diag = next(b for b in row if b['stream']==r['seed'])
                    for name,v in a['validation'].items():
                        self.assertEqual(diag[name],v)
