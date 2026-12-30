import csv,io,sqlite3,unittest
from review_r19 import HEADER,import_sheet
from reconcile_r19 import SCHEMA

def sheet(*rows):
    buf=io.StringIO()
    w=csv.writer(buf)
    w.writerow(HEADER)
    for key,n,choice in rows:
        w.writerow([key,n]+(['已核','人工比对','待核','未查明',choice,'测试'] if choice else ['']*6))
    return buf.getvalue().encode('utf-8-sig')

class DoubleReview(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.executescript('PRAGMA foreign_keys=ON;'+SCHEMA)
        self.db.execute("insert into shard values('test','test','0','p','sha','unknown',2)")
        for i,name in enumerate(['one','two'],1):
            self.db.execute("insert into origin values('test',?,?,null,?,?,?,'hold',?)",(i,i,name,'g','tag',i))
            self.db.execute("insert into sample values(?,'test',?,?,?,'sha')",(name,i,i,i))
        self.db.commit()
    def write(self,slot='A',user='qa',rows=(('one',1,'退修'),)):
        with self.db:return import_sheet(self.db,slot,user,sheet(*rows))
    def test_split(self):
        self.write(rows=[('two',2,'1'),('one',1,'')])
        self.assertEqual(self.write('B','qb',[('two',2,'2')]),1)
        self.assertEqual(self.db.execute("select progress,train_allowed from summary where id='two'").fetchone(),('disagree',0))
    def test_same_reviewer(self):
        self.write()
        with self.assertRaises(sqlite3.IntegrityError):self.write('B',' ＱＡ ')
        with self.assertRaises(ValueError):self.write('A','qb')
    def test_replay(self):
        self.write()
        with self.assertRaises(ValueError):self.write()
        with self.assertRaises(ValueError):self.write(rows=[('one',1,'可用')])
        self.assertEqual(self.write(rows=[('one',1,'退修'),('two',2,'均可')]),1)
    def test_invalid(self):
        for bad in [('one',1,'退修'),('two',1,'退修'),('missing',1,'退修'),('two',2,'可用'),('two',2,'放行')]:
            with self.assertRaises(ValueError):self.write(rows=[('one',1,'可用'),bad])
            self.assertEqual(self.db.execute('select count(*) from opinion').fetchone()[0],0)
    def test_agreement_never_releases(self):
        self.write(rows=[('one',1,'可用')])
        self.write('B','qb',[('one',1,'可用')])
        self.assertEqual(self.db.execute("select progress,train_allowed from summary where id='one'").fetchone(),('agree',0))
        self.assertEqual(self.db.execute('select count(*) from training').fetchone()[0],0)
