import unittest
from lexical15 import rank
from quality15 import date_check,static_code,anchors

class Check(unittest.TestCase):
    def test_dates(self):
        q='2022年1月1日到2022年3月31日多少天'
        self.assertTrue(date_check(q,'91天'))
        for a in ('89天','90天'):self.assertFalse(date_check(q,a))
    def test_code(self):
        s='```python\ndef f(): return 1\n```'
        self.assertEqual(static_code(s,'["assert g()==1"]'),'no_direct_test_link')
        self.assertEqual(static_code(s,'["assert f()==1"]'),'static_link_only')
        self.assertEqual(static_code(s,'["assert"]'),'parse_issue')
    def test_tie(self):
        rows=[dict(prompt='甲',answer='乙',source=s,key=s+str(i)) for s in ('aya','coig','belle') for i in range(50)]
        self.assertTrue(all(x['weak'] and x['zero'] for x in rank(rows,1).values()))
    def test_math(self):
        self.assertEqual(len(anchors()),21)
        self.assertEqual(anchors()[39107],21)
