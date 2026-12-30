"""Exercise the real loss and optimizer, without downloading weights."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
try:
    import torch
except ModuleNotFoundError:
    torch=None
if torch is not None:
    import train


@unittest.skipIf(torch is None,'CPU torch required')
class Fit(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(1)
        class Tiny(torch.nn.Module):
            def __init__(self):
                super().__init__()
                self.table=torch.nn.Parameter(torch.zeros(16,16))
                self.fixed=torch.nn.Parameter(torch.ones(1),requires_grad=False)
            def forward(self,input_ids,use_cache,logits_to_keep):
                return SimpleNamespace(logits=self.table[input_ids][:,-logits_to_keep:]*self.fixed)
        self.model=Tiny()
        self.rows=[dict(prompt=str(i),chosen='a',rejected='b') for i in range(8)]

    @staticmethod
    def encode(q,a):
        return [14,int(q),9 if a=='a' else 10,15],2

    def test_stages(self):
        for arm,steps in [('C',[8]),('D',[2]),('E',[4,1])]:
            with self.subTest(arm=arm):
                self.model.table.data.zero_()
                seen=train.fit(self.model,self.rows,self.encode,arm,lr=.01,budget=8)
                self.assertEqual([s['steps'] for s in seen],steps)
                self.assertGreater(float(self.model.table[:8,9].detach().sum()),0)
                self.assertEqual(float(self.model.table[14].detach().abs().sum()),0)
                self.assertEqual(self.model.fixed.item(),1)
                if arm!='C':
                    self.assertEqual(seen[-1]['reference_tokens'],seen[-1]['policy_tokens'])

    def test_fail_before_mutation(self):
        for rows,n in [([dict(r,rejected=None) for r in self.rows],8),(self.rows,9)]:
            with self.assertRaises(ValueError):
                train.fit(self.model,rows,self.encode,'E',budget=n)
            self.assertEqual(self.model.table.detach().abs().sum().item(),0)

    def test_reviews(self):
        q=dict(id='demo',prompt='unit test only',rubric='placeholder')
        form=[dict(id=q['id'],key=train.sha(q))]
        a=[dict(form[0],reviewer='A',decision='accept',reason='checked')]
        b=[dict(a[0],reviewer='B')]
        with patch.object(train,'prepare',return_value=form):
            self.assertEqual(train.checked_holdout([q],[a,b]),train.sha([a,b]))
            for second in (a,[dict(b[0],decision='revise')],[dict(b[0],key='stale')]):
                with self.assertRaises(ValueError):
                    train.checked_holdout([q],[a,second])
