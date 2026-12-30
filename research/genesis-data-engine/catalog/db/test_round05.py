import unittest,sqlite3
from warehouse import SCHEMA,dump
from audit04 import expand,audit
from round05 import tasks,extend


class Revision(unittest.TestCase):
    def test_math(self):
        rows=list(tasks())
        self.assertEqual(len(set(d['prompt'] for d in rows)),48)
        self.assertEqual([int(d['example']) for d in rows[:6]],[8,92,14,21,8,91])

    def test_versions(self):
        db=sqlite3.connect(':memory:')
        db.executescript(SCHEMA)
        db.execute("insert into source values('Genesis','internal','{}')")
        expand(db)
        audit(db)
        def versions():
            return dict(db.execute("select id,payload from item where artifact='thinking04'"))
        old=versions()
        extend(db)
        self.assertEqual(sum(old[k]!=v for k,v in versions().items()),4)
        self.assertEqual(audit(db)['grades'],{'B':72})
        with self.assertRaises(ValueError): extend(db)
