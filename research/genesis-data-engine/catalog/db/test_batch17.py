import unittest
from batch17 import analyze
from tools17 import validate
class Checks(unittest.TestCase):
    def test_filters(self):
        cases=['assert k()=='+str(i) for i in range(3)]
        fn='def k(): return 2'
        self.assertEqual(analyze(fn,cases)[0],'eligible')
        self.assertEqual(analyze(fn,cases+['k()'])[0],'missing_assert')
        self.assertEqual(analyze(fn,[cases[0]]*3)[0],'few_tests')
        self.assertEqual(analyze('import os\n'+fn,cases)[0],'outside_scope')
        self.assertEqual(analyze('def x():return 2',cases)[0],'indirect')
        self.assertEqual(analyze(fn,cases)[1],analyze(fn+' # same',cases)[1])
    def test_types(self):
        t=[dict(name='read',parameters=dict(properties={'x':{'type':'integer'}},required=['x']))]
        for a,s in [({},'missing'),({'x':False},'type'),({'x':3},'shape_ok'),({'x':2,'y':3},'extra')]:
            self.assertEqual(validate(t,[dict(name='read',arguments=a)]),s)
