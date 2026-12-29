import json, re, unittest
from unittest.mock import patch
import data

class Pilot(unittest.TestCase):
    def test_pilot(self):
        rows=data.read(data.ROOT/'cai/seeds.json')
        targets=data.read(data.ROOT/'cai/targets.json')
        self.assertEqual(len(rows),48)
        self.assertEqual([x['id'] for x in rows],[x['id'] for x in targets])
        data.check_split(rows,[])
        doc=(data.ROOT/'full/Constitution.zh.md').read_text()
        part=doc.split('**关于思考的自由**')[1].split('<a id="s06">')[0]
        abilities=re.findall(r'(?m)^\d+\. \*\*(.+?)\*\*',part)
        self.assertEqual(len(abilities),12)
        self.assertEqual([t['focus'] for t in targets[8:32:2]],abilities)
        for i in range(8,len(rows),2):
            a,b=rows[i:i+2]
            self.assertEqual(a['id'][:-1],b['id'][:-1])
            self.assertEqual(a['section'],b['section'])
            self.assertEqual(targets[i]['focus'],targets[i+1]['focus'])
            self.assertNotEqual(targets[i]['criterion'],targets[i+1]['criterion'])
        for r,t in zip(rows,targets):
            self.assertEqual(set(r),{'id','author','prompt','section','source','rights'})
            self.assertEqual(t['status'],'unreviewed')
            self.assertTrue(t['example'].strip() and t['criterion'].strip())
            with patch.object(data,'ask',side_effect=['demo1','demo2','demo3']) as mock:
                data.generate(r,'offline-fixture')
                self.assertEqual(mock.call_count,3)
                self.assertEqual(mock.call_args_list[0].args[1],[{'role':'user','content':r['prompt']}])
                for k in (1,2):
                    system,user=mock.call_args_list[k].args[1]
                    self.assertEqual(json.loads(user['content']),[r['prompt'],'demo1','demo2'][:k+1])
                    clause=doc.split('<a id="'+r['section']+'"></a>')[1].split('<a id=')[0]
                    self.assertEqual(system['content'].split('\n',1)[1],clause)
