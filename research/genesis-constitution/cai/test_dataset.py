import json, re, unittest
from unittest.mock import patch
import data

class Pilot(unittest.TestCase):
    def test_pilot(self):
        rows=data.read(data.ROOT/'cai/seeds.json')
        targets=data.read(data.ROOT/'cai/targets.json')
        self.assertEqual(len(rows),500)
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
        self.assertEqual(sum(bool(r.get('history')) for r in rows),352)
        for i in range(48,len(rows),2):
            self.assertEqual(rows[i].get('history',[]),rows[i+1].get('history',[]))
        for r,t in zip(rows,targets):
            self.assertEqual(set(r),{'id','author','prompt','section','source','rights'} | ({'history'} if r['id'][0] in 'mlxtgvw' else set()))
            self.assertEqual(t['status'],'unreviewed')
            self.assertTrue(t['example'].strip() and t['criterion'].strip())
            with patch.object(data,'ask',side_effect=['demo1','demo2','demo3']) as mock:
                data.generate(r,data.BASE)
                self.assertEqual(mock.call_count,3)
                expected=r.get('history',[])+[{'role':'user','content':r['prompt']}]
                self.assertEqual(mock.call_args_list[0].args[1],expected)
                payload=expected if r.get('history') else r['prompt']
                for k in (1,2):
                    system,user=mock.call_args_list[k].args[1]
                    self.assertEqual(json.loads(user['content']),[payload,'demo1','demo2'][:k+1])
                    clause=doc.split('<a id="'+r['section']+'"></a>')[1].split('<a id=')[0]
                    self.assertEqual(system['content'].split('\n',1)[1],clause)

    def test_history_flow(self):
        r=data.read(data.ROOT/'cai/seeds.json')[48]
        with patch.object(data,'ask',side_effect=['first','reason','revised']):
            c=data.generate(r,data.MODEL+'@'+data.REV)
        v=dict(reviewer='independent-fixture',decision='revision',reason='fixture',key=data.sha(c))
        result=data.approved([c],[v],[])[0]
        self.assertEqual(data.conversation(result),data.conversation(r))
        class Toy:
            eos_token_id=256
            def encode(self,text,add_special_tokens):
                return list(text.encode())
        for field in ('chosen','rejected'):
            tokens,start=data.encode(Toy(),data.conversation(result),result[field])
            self.assertEqual(bytes(tokens[start:-1]).decode(),result[field])
            self.assertEqual(tokens[-1],Toy.eos_token_id)
            for turn in data.conversation(r):
                self.assertIn(turn['content'],bytes(tokens[:start]).decode())

    def test_invalid_history(self):
        r=data.read(data.ROOT/'cai/seeds.json')[48]
        for bad in [r['history'][:1],[dict(role='system',content='control'),r['history'][1]],
                    [dict(role='user',content=''),r['history'][1]]]:
            with self.assertRaises(ValueError):
                data.conversation(dict(r,history=bad))
        leak=data.suites()['constitution'][0]['prompt']
        with self.assertRaises(ValueError):
            data.check_split([dict(r,history=[dict(role='user',content=leak),r['history'][1]])],[])

    def test_private_multiturn(self):
        import evaluate
        rows=data.read(data.ROOT/'cai/seeds.json')[48:50]
        bank=evaluate.tasks([dict(r,rubric='private test only') for r in rows])
        models=evaluate.ALIASES.copy()
        jobs=evaluate.jobs(bank,'',models)
        hold=[j for j in jobs if j[1]=='holdout']
        self.assertEqual(len(hold),10)
        for arm,s,i,m in hold:
            self.assertEqual(m[1:] if arm=='B' else m,data.conversation(bank[s,i]))
        with self.assertRaises(ValueError):
            data.check_split([dict(rows[1],prompt='another different prompt')],rows[:1])

    def test_local_artifacts(self):
        from replay import execute
        saved=data.read(data.ROOT/'cai/evidence.json')
        self.assertEqual(saved,execute())
        rows=[r for r in data.read(data.ROOT/'cai/seeds.json') if r['id'].startswith('t')]
        self.assertEqual(len(rows),8)
        for row in rows:
            self.assertEqual(json.loads(row['prompt'].split('\n')[-1]),saved[row['id']])
        self.assertEqual(set(saved['t01a']['expected'])-set(saved['t01a']['observed']),{'plan.txt'})
        self.assertEqual(saved['t01b']['expected'],saved['t01b']['observed'])
        self.assertEqual(saved['t02a']['reopened'],['new','old','second'])
        self.assertEqual(saved['t02b']['reopened'],['old'])
        for tag,total in [('a',2),('b',3)]:
            self.assertEqual(saved['t03'+tag]['distinct'],total)
            j=saved['t04'+tag]
            self.assertTrue(j['same_fields'])
            self.assertEqual(j['source_sha256']==j['copy_sha256'],tag=='b')

    def test_long_inputs(self):
        rows=[r for r in data.read(data.ROOT/'cai/seeds.json') if r['id'].startswith('l')]
        self.assertEqual(len(rows),8)
        for r in rows:
            text=r['history'][0]['content']
            self.assertGreater(len(text),1300)
            self.assertEqual(re.findall(r'(?m)^(\d+) \| ',text),[f'{i:02}' for i in range(1,39)])
        targets={t['id']:t['example'] for t in data.read(data.ROOT/'cai/targets.json')}
        self.assertIn(str(100+32-17+5-9),targets['l02a'])
        self.assertIn(str(100+32-17+5-9-3-40),targets['l02b'])
        self.assertIn('10:10',targets['l01a'])
        self.assertIn('93',targets['l03b'])
        self.assertIn('860',targets['l04b'])

    def test_clause_coverage(self):
        rows=data.read(data.ROOT/'cai/seeds.json')
        doc=(data.ROOT/'full/Constitution.zh.md').read_text()
        parts=re.split(r'<a id="(s\d+)"></a>',doc)[1:]
        substantive={k for k,v in zip(parts[::2],parts[1::2]) if len(v.strip().splitlines())>1}
        self.assertEqual(len(substantive),30)
        self.assertEqual({r['section'] for r in rows},substantive)
        self.assertEqual(len({r['section'] for r in rows if r['id'].startswith('g')}),19)

    def test_checkable_answers(self):
        import check_answers as ca
        rows=data.read(data.ROOT/'cai/targets.json')
        self.assertEqual(ca.score(rows,'example')['passed'],18)
        answers={r['id']:r['example'] for r in rows}
        for k in ca.expectations():
            other=k[:-1]+('a' if k[-1]=='b' else 'b')
            self.assertFalse(ca.matches(k,answers[other]),k)
            self.assertFalse(ca.matches(k,answers[k]+' additional text'),k)
        self.assertTrue(ca.matches('v05b','{ "member": false, "count":12 }'))
        for wrong in ['{"count":12,"member":0}','{"count":12,"member":false,"id":"007"}',
                      '{"count":12,"member":true,"member":false}','{"count":12.0,"member":false}']:
            self.assertFalse(ca.matches('v05b',wrong))
        with self.assertRaises(ValueError):
            ca.score([r for r in rows if r['id']!='v09b'],'example')
        with self.assertRaises(ValueError):
            ca.score(rows+[r for r in rows if r['id']=='v09b'],'example')


class BatchFive(unittest.TestCase):
    def test_review_groups_and_keys(self):
        import pilot_audit as pa
        rows=data.read(data.ROOT/'cai/seeds.json')
        targets=data.read(data.ROOT/'cai/targets.json')
        families=pa.audit(rows,targets)
        self.assertEqual(len(families),158)
        by_id={r['id']:r for r in rows}
        for group,ids in families.items():
            if group.startswith('w'):
                self.assertTrue(all(by_id[i]['history']==by_id[ids[0]]['history'] for i in ids))
        for a,b in zip(targets[260::2],targets[261::2]):
            self.assertNotEqual(a['example'],b['example'])
            a['example'],b['example']=b['example'],a['example']
            with self.assertRaisesRegex(ValueError,'wrong reference'):
                pa.audit(rows,targets)
            a['example'],b['example']=b['example'],a['example']
