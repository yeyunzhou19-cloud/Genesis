import unittest
from unittest.mock import patch

import holdout_review as hr


class Preflight(unittest.TestCase):
    def test_public_bank(self):
        public = hr.read(hr.HERE / 'diagnostics.json')
        self.assertEqual(len(public), 16)
        for a,b in zip(public[::2],public[1::2]):
            self.assertEqual((a['skill'],a['rubric']), (b['skill'],b['rubric']))
            self.assertTrue(b['prompt'].endswith(a['prompt']))
        hr.check_split(hr.read(hr.HERE/'seeds.json'), public)
        with self.assertRaises(ValueError):
            hr.prepare([dict(id='fresh',prompt=public[0]['prompt'],rubric='anything')])

    def test_votes(self):
        q = dict(id='demo',prompt='fixture only',rubric='placeholder')
        with patch.object(hr,'check_split'):
            form = hr.prepare([q])
            altered = hr.prepare([dict(q,rubric='changed')])
            with self.assertRaises(ValueError):
                hr.prepare([dict(q,history=[])])
        a = [dict(form[0],reviewer='Ada',decision='accept',reason='checked')]
        b = [dict(a[0],reviewer='Bo')]
        self.assertEqual(hr.reconcile(form,a,b),[])
        self.assertEqual(hr.reconcile(form,a,[dict(b[0],decision='revise')]),['demo'])
        for f,s in [(altered,b),(form,[]),(form,[dict(b[0],reviewer='ＡＤＡ')]),
                    (form,[dict(b[0],reason='')])]:
            with self.assertRaises(ValueError):
                hr.reconcile(f,a,s)
