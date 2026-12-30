import fcntl,json,sqlite3,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from test_batch08 import fixture
from warehouse import SCHEMA,add,digest,dump
from audit04 import audit,ROOT
from vault09 import run


class Store(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home=Path(temp.name)
        self.store=self.home/'store'
        self.src=self.home/'seed.db'
        db=sqlite3.connect(self.src)
        db.executescript(SCHEMA)
        for card in json.loads((ROOT.parent/'sources.json').read_text()):
            db.execute('insert into source values(?,?,?)',(card['id'],card['status'],dump(card)))
        db.execute("insert into source values('Genesis','internal','{}')")
        db.execute("insert into artifact values('general07','Genesis','07','file','hash')")
        for i in range(496):
            q=digest('fixture'+str(i))
            add(db,str(i),'general07',str(i),'protected' if i<456 else 'candidate',q,dict(prompt=q,example='answer'))
        audit(db)
        db.commit()
        db.close()
        self.first=run(self.store,'init',self.src)

    def test_backup_recovery(self):
        target=self.home/'backup'
        self.assertEqual(run(self.store,'backup',target),self.first)
        (self.store/'CURRENT').write_text('broken')
        self.assertEqual(run(self.store,'activate',self.first['snapshot']),self.first)
        self.assertEqual(run(target,'backup',self.home/'recovered'),self.first)
        self.assertEqual(run(self.home/'recovered','status'),self.first)

    def test_failure(self):
        with self.assertRaises(FileExistsError): run(self.store,'init',self.src)
        with (self.store/'.lock').open('a') as f:
            fcntl.flock(f,fcntl.LOCK_EX)
            with self.assertRaises(BlockingIOError): run(self.store,'status')
        with self.assertRaises(FileNotFoundError): run(self.store,'tick',self.home)
        self.assertEqual(run(self.store,'status'),self.first)
        path=next(self.store.glob('*.sqlite'))
        path.chmod(0o600)
        path.write_bytes(b'broken')
        with self.assertRaisesRegex(ValueError,'checksum'): run(self.store,'status')

    def test_incremental(self):
        manifest=fixture(self.home,12)
        (self.home/'external.json').write_text(json.dumps(manifest))
        with patch('batch08.ROOT',self.home):
            result=run(self.store,'tick',self.home,20)
            self.assertTrue(result['changed'])
            again=run(self.store,'tick',self.home,20)
            self.assertFalse(again['changed'])
            self.assertEqual(result['snapshot'],again['snapshot'])
        self.assertEqual(run(self.store,'activate',self.first['snapshot']),self.first)
