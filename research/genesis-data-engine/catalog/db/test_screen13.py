import unittest
from screen13 import check,extract,digest,norm

class Checks(unittest.TestCase):
    def test_filters(self):
        p={digest(norm('题目'))}
        seen=set()
        for parts,result in [(['q','a','题目','b'],'protected'),(['q','a@b.com'],'risk'),(['q','q'],'echo'),(['q',None],'invalid'),(['q','a'],'queued'),(['Ｑ','b'],'repeat_start')]:
            self.assertEqual(check(parts,p,seen),result)
    def test_roles(self):
        self.assertIsNone(extract('chat',dict(messages=[dict(role='assistant')]*2)))
        self.assertEqual(extract('thinking',dict(user='q',analysis='hidden',final='a'))[0],['q','a'])
    def test_context(self):
        self.assertNotEqual(extract('coig',dict(instruction='翻译',input='甲')),extract('coig',dict(instruction='翻译',input='乙')))
    def test_open(self):
        row=dict(messages=[dict(role=r,content=c) for r,c in zip(['user','assistant','user'],'abc')])
        parts,kind=extract('chat',row)
        self.assertEqual(kind,'open_multi')
        self.assertEqual(check(parts,{digest('c')},set()),'protected')
