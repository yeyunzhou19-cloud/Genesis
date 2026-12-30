import hashlib,json,sqlite3,tempfile,unittest,sys
import pyarrow as pa
import pyarrow.parquet as pq
from batch08 import ROOT,run,Path
from warehouse import SCHEMA,add,dump,digest


def fixture(folder,n,protected='protected'):
    manifest=json.loads((ROOT/'external.json').read_text())
    for tag,entry in manifest.items():
        rows=[]
        for i in range(n):
            q=digest(tag+str(i)).replace('1','z')+'?'+'文本'*(i%3*100)
            if tag=='dialog':
                for role in ['prompter','assistant']:
                    root=role=='prompter'
                    rows.append(dict(message_id=role+str(i),parent_id=None if root else 'prompter'+str(i),
                        message_tree_id='tree'+str(i),role=role,text=q if root else 'reply',lang='zh',
                        rank=0,deleted=False,review_result=True))
            elif tag=='code':
                rows.append(dict(input=q,output='print(1)',domain='test',average_test_score=1))
            else:
                rows.append(dict(problem=q,solution='result'))
        if tag=='math':
            rows.extend([rows[0],dict(problem='mail',solution='x@example.org'),
                         dict(problem=protected,solution='ignore'),dict(problem='echo',solution='echo')])
        if tag=='code': rows.append(dict(rows[0],average_test_score=0))
        path=folder/(tag+'.parquet')
        pq.write_table(pa.Table.from_pylist(rows),path)
        entry[-1]=hashlib.sha256(path.read_bytes()).hexdigest()
    return manifest


class Batch(unittest.TestCase):
    def test_flow(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            old,new,again=[folder/f for f in ('old','new','again')]
            db=sqlite3.connect(old)
            db.executescript(SCHEMA)
            db.execute('create table audit04(id text)')
            for card in json.loads((ROOT.parent/'sources.json').read_text()):
                db.execute('insert into source values(?,?,?)',(card['id'],card['status'],dump(card)))
            db.execute("insert into source values('Genesis','internal','{}')")
            db.execute("insert into artifact values('general07','Genesis','07','file','hash')")
            for i in range(496):
                q='protected' if not i else digest('fixture'+str(i))
                add(db,str(i),'general07',str(i),'protected' if i<456 else 'candidate',q,dict(prompt=q,example='answer'))
            db.commit()
            db.close()
            manifest=fixture(folder,12)
            with self.assertRaises(ValueError):
                run(old,new,folder,20,json.loads((ROOT/'external.json').read_text()))
            self.assertFalse(new.exists())
            result=run(old,new,folder,20,manifest)
            self.assertEqual(result['summary']['grades']['C'],36)
            self.assertEqual(result['intake']['math'],dict(added=12,seen_group=1,sensitive_or_control=1,exact_overlap=1,echo=1))
            self.assertEqual(result['intake']['code']['source_filter'],1)
            self.assertEqual(sum(result['intake']['sample'].values()),9)
            with self.assertRaisesRegex(ValueError,'no new'):
                run(new,again,folder,20,manifest)
            self.assertFalse(again.exists())


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:
        folder=Path(d)
        result=run(Path(sys.argv[1]),folder/'temporary.db',folder,501,fixture(folder,500,'ignore'))
        print(json.dumps(dict(synthetic_only=True,**result),indent=2))
