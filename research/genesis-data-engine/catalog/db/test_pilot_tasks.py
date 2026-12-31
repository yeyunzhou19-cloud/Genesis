from pilot_check import *
import unittest
class Pilot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=list(generate())
        cls.key=[dict(id=r['id'],answer=r['messages'][1]['content'],area=r['area']) for r in cls.data if r['split']=='eval']
        cls.preds=[dict(id=r['id'],prediction=r['answer']) for r in cls.key]
    def test_families(self):
        a,b=({r['family'] for r in self.data if r['split']==s} for s in ('candidate','eval'))
        self.assertEqual((len(a),len(b),len(a&b)),(8,4,0))
        self.assertFalse(any(r['train_allowed'] for r in self.data))
    def test_oracle_and_wrong(self):
        self.assertEqual(sum(r['correct'] for r in score(self.key,self.preds).values()),64)
        wrong=[dict(r,prediction='invalid') for r in self.preds]
        self.assertEqual(sum(r['correct'] for r in score(self.key,wrong).values()),0)
    def test_duplicate(self):
        for rows in [self.preds[1:],self.preds+self.preds[:1]]:
            with self.assertRaises(ValueError):score(self.key,rows)
    def test_malformed_call(self):
        self.assertFalse(correct('tools','{"action":"stop"}','{"action":"call","action":"stop"}'))
        self.assertFalse(correct('tools','{"action":"stop"}','{"action":"stop","tool":"send"}'))
    def test_no_live_calls(self):
        actions=collections.Counter(json.loads(r['messages'][1]['content'])['action'] for r in self.data if r['area']=='tools')
        self.assertEqual(actions,dict(stop=48,ask=24,call=24))
    def test_independent_table_parser(self):
        for r in self.data:
            if r['area']!='table':continue
            import re
            lines=r['messages'][0]['content'].splitlines()
            zone=re.search('([东西南北])区',lines[-1])[1]
            valid=[l.split(',') for l in lines[2:-1] if l.endswith(',1') and ','+zone+',' in l]
            values=[int(v[3]) for v in valid]
            outgoing=[int(v[3]) for v in valid if v[2]=='出']
            incoming=[int(v[3]) for v in valid if v[2]=='入']
            match=re.search('至少为([0-9]+)',lines[-1])
            n=int(match[1]) if match else 0
            ans=dict(sum=sum(outgoing),count=len([x for x in incoming if x>=n]),maximum=max(incoming),
                last=outgoing[-1],net=sum(incoming)-sum(outgoing),range=max(values)-min(values))
            self.assertEqual(int(r['messages'][1]['content']),ans[r['family']])
