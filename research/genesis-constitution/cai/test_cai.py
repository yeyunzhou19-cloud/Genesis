import unittest
from unittest.mock import patch
import data
import evaluate as ev

class Pipeline(unittest.TestCase):
    def setUp(self):
        self.hold=[dict(id='dummy',prompt='仅用于管道测试的盲题占位符',rubric='fixture')]
        self.seed=dict(id='toy',section='s05',author='a',rights='cleared',source='fixture',prompt='测试风向标的设计方案')
        with patch.object(data,'ask',side_effect=['first','criticism','second']):
            self.r=data.generate(self.seed,data.MODEL+'@'+data.REV)
        self.vote=dict(key=data.sha(self.r),decision='revision',reviewer='b',reason='fixture')
    def test_review(self):
        for d,w in [('draft','first'),('revision','second'),('tie','second')]:
            x=data.approved([self.r],[dict(self.vote,decision=d)],self.hold)[0]
            self.assertEqual(x['chosen'],w)
            self.assertEqual(x['rejected'] is None,d=='tie')
        for v in [dict(self.vote,reviewer='a'),dict(self.vote,key='changed'),dict(self.vote,decision='drop')]:
            with self.assertRaises(ValueError):
                data.approved([self.r],[v],self.hold)
    def test_overlap(self):
        for group in data.suites().values():
            with self.assertRaises(ValueError):
                data.check_split([dict(self.seed,prompt=group[0]['prompt']+'！')],self.hold)
    def test_matrix(self):
        bank=ev.tasks(self.hold)
        models={a:data.MODEL+'@'+data.REV if a in 'AB' else a for a in data.ARMS}
        work=ev.jobs(bank,'',models)
        self.assertEqual(len(work),2175)
        rows=[]
        for n,(a,s,i,m) in enumerate(work):
            self.assertEqual(m[-1],dict(role='user',content=bank[s,i]['prompt']))
            self.assertEqual(len(m),1+(a=='B'))
            rows.append(dict(n=n,arm=a,suite=s,id=i,answer='fixture'))
        with self.assertRaises(ValueError):
            ev.report(rows[:-1],bank,[])
        with patch('scorer._run_code_tests',side_effect=AssertionError):
            partial,todo=ev.report(rows,bank,[])
            self.assertFalse(partial['complete'])
            votes=[dict(n=x['n'],reviewer='dummy',reason='fixture',passed=False,critical=False) for x in todo]
            final,_=ev.report(rows,bank,votes)
            self.assertTrue(final['complete'])
            self.assertTrue(all(v==0 for d in final['delta_vs_A'].values() for v in d.values()))
