import json
from pathlib import Path
import unittest
import conditional as c

np = c.np


class Conditional(unittest.TestCase):
    def test_answer_key(self):
        seq = np.array([[0,1,2,3,4,5],[3,2,4,5,6,7]])
        for i,expected in enumerate([[0,3],[1,2],[2,5],[5,6]]):
            x,y = c.encode(seq,np.full(2,i))
            np.testing.assert_array_equal(y,expected)
            np.testing.assert_array_equal(x[:,-1],8+i)

    def test_no_overlap(self):
        train,test = c.split()
        codes = np.ravel_multi_index(np.vstack((train,test)).T,(8,)*6)
        self.assertEqual(len(np.unique(codes)),8**6)
        self.assertEqual(len(test),1024)
        self.assertEqual(len(train),8**6-1024)

    def test_paired_data(self):
        train,_ = c.split()
        x0,y0 = next(c.stream(train,41,1,0))
        for k in c.COUNTS:
            x,y = next(c.stream(train,41,1,k))
            np.testing.assert_array_equal(x[:,:6],x0[:,:6])
            np.testing.assert_array_equal(y[k:],y0[k:])
            self.assertEqual((x[:,-1]<10).sum(),k)

    def test_archive(self):
        rows = json.loads(Path(__file__).with_name('results.json').read_text())['runs']
        self.assertEqual(tuple(r['seed'] for r in rows),c.g.SEEDS)
        self.assertLess(abs(c.LONG*c.g.cost(2)/(400*c.g.cost(3))-1),.001)
        for r in rows:
            self.assertEqual(r['drift'],0)
            self.assertEqual(len(r['arms']),12)
            self.assertEqual({(a['depth'],a['steps'],a['replay']) for a in r['arms']},
                             {(d,n,k/32) for k in c.COUNTS for d,n in [(2,400),(2,c.LONG),(3,400)]})
            for a in r['arms']:
                self.assertEqual(a['macs'],a['steps']*32*c.g.cost(a['depth']))
                self.assertEqual(a['balanced'],(a['old']+a['new'])/2)
                self.assertEqual(a['balanced'],np.mean(a['by_query']))
