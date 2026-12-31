import copy,json,sqlite3,tempfile,unittest
from pathlib import Path
from plan_versions import compare,save,verify_revision
from release_plan import WEIGHTS,SCHEMA,alloc,grade_code,plan,preflight,require

class InventoryTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
    def test_rounding(self):
        for n in [1,7,11,999,1000000]:
            self.assertEqual(sum(alloc(WEIGHTS,n).values()),n)
            self.assertEqual(alloc(WEIGHTS,n),alloc(dict(reversed(list(WEIGHTS.items()))),n))
    def test_bad_weights(self):
        for w in [{},{**WEIGHTS,'science':26},{**WEIGHTS,'long':-1,'code':31},{**WEIGHTS,'constitution':True}]:
            with self.assertRaises(ValueError):alloc(w,100)
    def test_override(self):
        self.assertEqual(grade_code({'passed','incomplete'})[0],1)
        self.assertEqual(grade_code({'passed','similar_code'})[0],1)
        self.assertEqual(grade_code({'passed'})[0],4)
        self.assertEqual(grade_code(set())[0],2)
    def test_stage_separation(self):
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.executescript(SCHEMA)
        db.execute("insert into source values(1,'sample','hash','tools')")
        for i,(stage,grade) in enumerate([('sft',4),('preference',3),('sft',1),('blocked',0)]):
            db.execute("insert into grades values(1,?,?,'fixture','tools',?)",(i,grade,stage))
        r=plan(db,WEIGHTS,100)['allocation']['tools']
        self.assertEqual(r,dict(target=15,sft_review=1,preference_review=1,priority=1,approved=0,sft_inventory_gap=14,approval_gap=15))
        self.assertEqual(db.execute('select count(*) from training').fetchone()[0],0)
    def test_idempotent(self):
        body={'schema':1,'training_ready':False,'mix':{'approved':0}}
        a=save(self.folder,body)
        self.assertEqual(a,save(self.folder,body))
        self.assertEqual(len(list(self.folder.iterdir())),1)
        (self.folder/(a['id']+'.json')).write_text('{}')
        with self.assertRaises(ValueError):save(self.folder,body)
    def test_no_escalation(self):
        with self.assertRaises(ValueError):save(self.folder,{'schema':1,'training_ready':True,'mix':{'approved':1}})
        a=save(self.folder,{'schema':1,'training_ready':False,'mix':{'approved':0}})
        a['body']['mix']['approved']=1
        with self.assertRaises(ValueError):verify_revision(a)
    def test_mismatched_inventory(self):
        values=[save(self.folder,dict(base=k,schema=1,training_ready=False,mix={'approved':0})) for k in 'ab']
        with self.assertRaises(ValueError):compare(*values)
    def test_changed_database(self):
        db=self.folder/'fake.db'
        db.write_bytes(b'changed')
        receipt=self.folder/'old'
        receipt.write_text('{"sha256":"wrong"}')
        with self.assertRaisesRegex(ValueError,'file changed'):preflight(db,receipt)
