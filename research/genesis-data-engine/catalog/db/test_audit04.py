import unittest,sqlite3,tempfile
from pathlib import Path
from warehouse import SCHEMA,add
from audit04 import audit,build,expand


class Audit(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.db.executescript(SCHEMA)
        self.db.execute("insert into source values('Genesis','internal','{}')")
        self.db.execute("insert into artifact values('test','Genesis','1','a','b')")

    def test_screen(self):
        def put(k,q,g='g',a='answer'):
            add(self.db,k,'test',g,'protected' if k=='p' else 'candidate',q,
                dict(seed=dict(prompt=q,history=[dict(content='shared')] if g=='g' else []),response=a))
        put('p','Blind question','protected')
        put('a','different')
        put('b','second')
        put('c','Ｂlind question!')
        put('d','mail',a='a@example.org')
        put('e','repeated')
        put('f','repeated')
        put('h','empty',a=' ')
        self.assertEqual(audit(self.db)['grades'],{'B':2,'Q':5})
        self.assertEqual(self.db.execute("select answer from audit04 where id='d'").fetchone()[0],'[REDACTED]')

    def test_pairs(self):
        expand(self.db)
        self.assertEqual(audit(self.db)['grades'],{'B':24})
        self.assertEqual(self.db.execute('select count(distinct group_id) from item').fetchone()[0],12)
        with self.assertRaises(sqlite3.IntegrityError): expand(self.db)

    def test_failure(self):
        with tempfile.TemporaryDirectory() as d:
            old,new=Path(d)/'a',Path(d)/'b'
            self.db.commit()
            with sqlite3.connect(old) as out: self.db.backup(out)
            with self.assertRaises(ValueError): build(old,new)
            self.assertFalse(new.exists())
            with self.assertRaises(FileExistsError): build(old,old)
