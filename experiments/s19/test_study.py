import unittest
from collections import Counter
from math import log2
from study import schedule, prefixes, score


class StudyTests(unittest.TestCase):
    def test_targets(self):
        docs = {i: '字' * i for i in (2, 64, 65, 66, 129, 132)}
        once, repeat = schedule(docs)
        self.assertEqual(sorted((k, j) for k, i, n in once for j in range(i+1, i+n+1)),
                         [(k, j) for k in docs for j in range(1, k)])
        self.assertEqual([b[2] for b in once], [b[2] for b in repeat])
        self.assertTrue(set(repeat) <= set(once))

    def test_prefix(self):
        self.assertEqual(list(prefixes('a\0bc', 4)), ['c', 'bc'])
        self.assertEqual(list(prefixes('abcdef', 6))[-1], 'bcdef')

    def test_score(self):
        table = {'': Counter({'\1': 3, '\2': 1}), '\1': Counter({'\2': 4})}
        row, = score(table, {1: ['\1\2\0']}, ['<unk>', '，', '字'])
        self.assertEqual((row['known'], row['correct'], row['han'], row['hits']), (1, 1, 1, 1))
        self.assertAlmostEqual(row['bits'], -log2((2*1.1/4.3+4)/6))
