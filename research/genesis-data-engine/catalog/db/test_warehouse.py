import sqlite3
import tempfile
import unittest
from pathlib import Path
import warehouse as w


class Tests(unittest.TestCase):
    def setUp(self):
        self.d = sqlite3.connect(':memory:')
        self.d.execute('PRAGMA foreign_keys=ON')
        self.d.executescript(w.SCHEMA)
        self.d.execute("INSERT INTO source VALUES('a','review','{}')")
        self.d.execute("INSERT INTO artifact VALUES('a','a','rev','path','sha')")
        w.add(self.d,'t','a','g','protected','Ａb c！',{})
        w.add(self.d,'x','a','g2','candidate','aBC',{})

    def tearDown(self):
        self.d.close()

    def test_overlap(self):
        self.assertEqual(w.report(self.d)['flags'],{'protected_overlap':1})
        self.assertEqual(self.d.execute('SELECT id FROM queue').fetchall(),[('x',)])

    def test_review(self):
        for key in ['t','missing']:
            with self.assertRaises(sqlite3.IntegrityError):
                self.d.execute("INSERT INTO review(item_id,reviewer,verdict,reason) VALUES(?,'r','recommend','test')",(key,))
        self.d.execute("INSERT INTO review(item_id,reviewer,verdict,reason) VALUES('x','r','recommend','test')")
        self.assertEqual(w.report(self.d)['training'],0)
        self.assertFalse(self.d.execute('SELECT id FROM queue').fetchall())

    def test_duplicate(self):
        with self.assertRaises(sqlite3.IntegrityError):
            w.add(self.d,'x','a','g','candidate','other',{})

    def test_no_clobber(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)/'old.db'
            target.write_bytes(b'preserve')
            with self.assertRaises(FileExistsError):
                w.build(Path(tmp),target)
            self.assertEqual(target.read_bytes(),b'preserve')

    def test_bad_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder/'cases.json').write_text('[]')
            with self.assertRaisesRegex(ValueError,'input mismatch'):
                w.build(folder,folder/'new.db')
            self.assertFalse((folder/'new.db').exists())
