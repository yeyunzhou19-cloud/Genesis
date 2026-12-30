import unittest
import sqlite3
from collections import Counter
from general import generate
from warehouse import SCHEMA,add,norm
from add_general import near,insert


class General(unittest.TestCase):
    def test_keys(self):
        rows=generate()
        self.assertEqual(Counter(r['verification'] for r in rows),{'editorial':28,'key_and_computation':80})
        self.assertEqual(len({norm(r['prompt']) for r in rows}),108)
        self.assertEqual(len({r['group'] for r in rows}),30)
        self.assertEqual(rows[-1]['example'],'周六\n下午')
        self.assertTrue(all(r['example'] and r['criterion'] for r in rows))

    def test_reject_overlap(self):
        db=sqlite3.connect(':memory:')
        db.executescript(SCHEMA)
        db.execute("INSERT INTO source VALUES('Genesis','internal','{}')")
        db.execute("INSERT INTO artifact VALUES('t','Genesis','v','test','x')")
        q=generate()[0]['prompt']
        add(db,'test','t','test','protected',q,dict(prompt=q+'！'))
        db.commit()
        with self.assertRaisesRegex(ValueError,'overlap'),db:
            insert(db)
        self.assertEqual(db.execute('SELECT count(*) FROM artifact').fetchone()[0],1)
        self.assertTrue(near('0123456789','0123456788'))
        db.close()

    def test_no_training(self):
        db=sqlite3.connect(':memory:')
        db.executescript(SCHEMA)
        db.execute("INSERT INTO source VALUES('Genesis','internal','{}')")
        result=insert(db)
        self.assertEqual(result['report']['training'],0)
        self.assertEqual(result['report']['flags']['unreviewed'],108)
        self.assertEqual(result['sha'],'8f2ae9e8d633ea5f915e74ea6593b168974381a9e9a001b2cceed0ee829083bb')
        db.close()
