import unittest,tempfile,sqlite3,json,zipfile
from pathlib import Path
from warehouse import SCHEMA,add
from registry19 import DDL,INDEXES,audit,connect,handoff,snapshot,raw_row,checksum
from handoff19 import pack

class Registry(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root=Path(d.name)
        self.old=self.root/'old.db'
        c=sqlite3.connect(self.old)
        c.executescript(SCHEMA+DDL+INDEXES)
        c.execute("insert into source values('Genesis','internal','{}')")
        c.execute("insert into artifact values('fixture','Genesis','0','f','h')")
        for i in range(456):add(c,str(i),'fixture',str(i),'protected','盲题'+str(i),{})
        c.commit()
        c.close()
        self.file=self.root/'pack.zip'
        self.new=self.root/'new.db'
        self.src=self.root/'rows'
        self.src.write_text(''.join(json.dumps(dict(prompt=q,answer='ok'))+'\n' for q in ['盲题1','例子','例子！']))

    def load(self,split='train'):
        pack(self.src,self.file,'sample','internal','1',split)
        return snapshot(self.old,self.new,lambda c:handoff(c,self.file))

    def test_duplicate_and_protected(self):
        before=checksum(self.old)
        result=self.load()
        self.assertEqual(result['states'],dict(pending=1,conflict=2))
        self.assertEqual(result['training'],0)
        db=connect(self.new,False)
        self.assertFalse(handoff(db,self.file))
        self.assertEqual(raw_row(db,self.root,'in-sample',1)['prompt'],'例子')
        with self.assertRaises(ValueError):raw_row(db,self.root,'in-sample',99)
        db.close()
        self.assertEqual(checksum(self.old),before)

    def test_eval(self):
        self.assertEqual(self.load('test')['states'],{'hold':3})
        with self.assertRaises(FileExistsError):snapshot(self.old,self.new,lambda c:None)

    def test_rollback(self):
        m=pack(self.src,self.file,'x','internal','2')
        for field,value in [('rows',8),('sha256','00'),('train_allowed',True)]:
            bad=self.root/'bad.zip'
            with zipfile.ZipFile(bad,'w') as z:
                z.writestr('rows.jsonl',self.src.read_bytes())
                z.writestr('manifest.json',json.dumps({**m,field:value}))
            with self.assertRaises(ValueError):snapshot(self.old,self.new,lambda c:handoff(c,bad))
            self.assertFalse(self.new.exists())
    def test_reuse_name(self):
        self.load()
        self.src.write_text('{"prompt":"changed","answer":"test"}')
        dst=self.root/'changed.zip'
        pack(self.src,dst,'sample','internal','2')
        with self.assertRaises(ValueError):snapshot(self.new,self.root/'later',lambda c:handoff(c,dst))

    def test_prior_policy(self):
        db=connect(self.old,False)
        db.execute("insert into source values('INTERNAL','eval','{}')")
        db.commit()
        db.close()
        self.assertEqual(self.load()['states'],{'hold':3})

    def test_later_test_data_blocks_pending(self):
        self.load()
        self.src.write_text('{"prompt":"例子","answer":"A"}')
        file=self.root/'eval.zip'
        pack(self.src,file,'public','internal','2','test')
        after=snapshot(self.new,self.root/'after',lambda c:handoff(c,file))
        self.assertEqual(after['states'],dict(conflict=3,hold=1))
