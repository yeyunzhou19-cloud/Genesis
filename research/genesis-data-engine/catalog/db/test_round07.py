import unittest
from collections import Counter,defaultdict
from round07 import tasks
from warehouse import norm


class Batch(unittest.TestCase):
    def test_coverage(self):
        rows=list(tasks())
        self.assertEqual(Counter(r['skill'] for r in rows),dict.fromkeys(['中文表达','知识问答','数学','编程','逻辑推理'],8))
        self.assertEqual(len({norm(r['prompt']) for r in rows}),40)
        for r in rows:
            if r['verification']=='editorial':
                self.assertTrue(r['criterion'].strip())

    def test_variation(self):
        answers=defaultdict(set)
        for r in tasks():
            if r['verification']=='crosscheck':
                answers[r['group']].add(r['example'])
        self.assertEqual({k:len(v) for k,v in answers.items()},dict(mean=4,sum=4,slice=4,filter=4,order=8))
