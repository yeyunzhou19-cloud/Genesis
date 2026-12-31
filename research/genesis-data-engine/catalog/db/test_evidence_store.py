import hashlib,sqlite3,tempfile,unittest
from pathlib import Path
from lookup_index import Index,append,sha
from evidence_store import SCHEMA,check_plan,unique

class StoreTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.h=hashlib.sha256(b'example').digest()
        self.sources=[(1,'one','a'*64,1)]
    def test_append_and_reopen(self):
        append(self.root,self.sources,[(1,1,self.h)])
        with Index(self.root) as old:
            append(self.root,[(1,'two','b'*64,1)],[(1,0,self.h)])
            self.assertEqual(old.find(self.h),[('one',1)])
        with Index(self.root,True) as idx:
            self.assertEqual(idx.find(self.h),[('one',1),('two',0)])
            self.assertFalse(idx.find(bytes(32)))
    def test_rollback(self):
        append(self.root,self.sources,[(1,1,self.h)])
        manifest=self.root/'catalog.json'
        before=sha(manifest)
        for rows in [[(2,0,self.h)],[(2,1,self.h),(2,1,bytes(32))]]:
            with self.assertRaises(ValueError):append(self.root,[(2,'b','b'*64,2)],rows)
            self.assertEqual(before,sha(manifest))
    def test_replay(self):
        append(self.root,self.sources,[(1,1,self.h)])
        for a,b in [('one','c'),('two','a')]:
            with self.assertRaises(ValueError):append(self.root,[(1,a,b*64,1)],[(1,2,self.h)])
    def test_tamper(self):
        append(self.root,self.sources,[(1,1,self.h)])
        file=next(self.root.glob('*.sqlite'))
        with file.open('r+b') as f:f.write(b'X')
        with self.assertRaises(ValueError):Index(self.root,True)
    def test_duplicate_evidence(self):
        with self.assertRaises(ValueError):unique([{'pos':3},{'pos':3}],'pos')
    def make_db(self):
        c=sqlite3.connect(':memory:')
        self.addCleanup(c.close)
        c.executescript('PRAGMA foreign_keys=ON;'+SCHEMA)
        for i in (1,2):
            c.execute("insert into zh values(?,?,?,?,?,'same_annotation','ok',?)",(i,i,self.h,self.h,self.h,i==1))
            c.execute('insert into pair values(?,?,?,?,?)',(i,self.h,1,bytes([i]),bytes([i+1])))
        c.execute("insert into nearest values(2,1,.5,.3,'probe')")
        c.execute('insert into probe values(2,0,1,?)',(self.h,))
        return c
    def test_group_priority(self):
        c=self.make_db()
        self.assertEqual(c.execute('select count(*),sum(derived_probe),sum(train_allowed) from worklist').fetchone(),(2,1,0))
        self.assertEqual(c.execute('select sum(train_allowed) from quarantine').fetchone(),(0,))
        self.assertFalse(c.execute('select * from training').fetchall())
    def test_guard(self):
        c=self.make_db()
        plan=self.root/'plan'
        for data in ['zh,1,A\nzh,2,B','probe,2,A\nzh,1,C','pair,1,A\npair,2,B','pair,5,A','zh,1,A\nzh,1,A']:
            plan.write_text('dataset,pos,bucket\n'+data)
            with self.assertRaises(ValueError):check_plan(c,plan)
        plan.write_text('dataset,pos,bucket\nzh,1,A\nprobe,2,A\npair,1,B\npair,2,B')
        self.assertEqual(check_plan(c,plan),dict(checked=4,groups=2,train_allowed=False))
