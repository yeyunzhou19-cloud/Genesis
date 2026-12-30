import json,re,unittest
from collections import Counter
from evidence14 import math_check,code_check
from scenarios14 import scenarios


class Evidence(unittest.TestCase):
    def test_math(self):
        x='```output\n0.25\n```\n'+r'\boxed{\frac{1}{4}}'
        self.assertEqual(math_check(x),'numeric_agreement')
        self.assertEqual(math_check(x.replace('0.25','1/3')),'numeric_difference')
        self.assertEqual(math_check(x+x),'no_unique_box')
        self.assertEqual(math_check(x.replace('0.25','1/0')),'invalid_number')

    def test_untrusted_tests(self):
        r=dict(average_test_score=1,unit_tests='["a","b","c"]',tests_execution_status='["pass","pass","pass"]',output='```python\npass\n```')
        self.assertEqual(code_check(r),'reported_pass')
        r['unit_tests']='["a","a","b"]'
        self.assertEqual(code_check(r),'few_distinct_tests')
        r['tests_execution_status']='["pass"]'
        self.assertEqual(code_check(r),'status_mismatch')

    def test_replay(self):
        counts=Counter()
        for row in scenarios():
            g=row['group']
            q=row['prompt']
            counts[g]+=1
            self.assertFalse(row['train_allowed'])
            t=row.get('trace')
            if g=='stock':
                self.assertEqual([x['tool'] for x in t],['find','stock'])
                self.assertEqual(t[0]['args'],{'sku':re.search(r'Z-\d+',q)[0]})
                self.assertEqual(t[1]['args'],t[0]['result'])
                need=int(re.search(r'取 (\d+) 件',q)[1])
                expected=sorted(s['site'] for s in t[1]['result'] if s['count']-need>=0)
            elif g=='retry':
                self.assertEqual(len(t),2 if t[0]['result']=='timeout' else 1)
                for x in t:
                    self.assertEqual(x['tool'],'status')
                    self.assertEqual(x['args']['room'],q.split('查询')[1].split('当前')[0])
                expected=dict(busy='已占用',free='空闲',denied='无权限',timeout='暂时无法确认')[t[-1]['result']]
            elif g=='pages':
                cursor='0'
                expected=[]
                seen=set()
                for call in t:
                    self.assertNotIn(cursor,seen)
                    seen.add(cursor)
                    self.assertEqual(call['tool'],'list_jobs')
                    self.assertEqual(call['args'],dict(project=re.search(r'Z-\d+',q)[0],cursor=cursor))
                    cursor=call['result']['next']
                    expected.extend(x['id'] for x in call['result']['items'] if x['done'] is False)
                self.assertIsNone(cursor)
            elif g=='capacity':
                targets=set(re.findall(r'场地-\d+',q.splitlines()[-1]))
                self.assertEqual(len(targets),5)
                expected=sum(sum(map(int,re.findall(r'可用 (\d+) 席',line))) for line in q.splitlines()[:-1] if line.split('｜')[0] in targets)
            elif g=='join':
                dept,limit=re.search(r'(\w+)组耗时严格超过(\d+)',q).groups()
                owned={k for k,d in re.findall(r'(工单-[\d-]+)｜归属部门为(\w+)组',q) if d==dept}
                slow={k for k,n in re.findall(r'(工单-[\d-]+)｜实际耗时(\d+)分钟',q) if int(n)>int(limit)}
                expected=len(owned & slow)
            else: self.fail(g)
            self.assertEqual(expected,row['reference'],row['id'])
        self.assertEqual(counts,dict.fromkeys(['stock','pages','retry','capacity','join'],32))

class Reviews(unittest.TestCase):
    def test_form(self):
        import csv,tempfile
        from pathlib import Path
        from progress14 import votes,HEADER
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'check.csv'
            def run(rows):
                with p.open('w',newline='') as f:
                    w=csv.writer(f)
                    w.writerow(HEADER)
                    w.writerows(rows)
                return votes(p,{'x':('sha','area')})
            row=['x','sha','area','A','通过','通过','待核','通过','通过','推荐','例']
            with self.assertRaises(ValueError):run([row])
            row[6]='审核记录 1'
            self.assertEqual(run([row])[1]['x'],'推荐')
            with self.assertRaises(ValueError):run([row,row])
            row[1]='old'
            with self.assertRaises(ValueError):run([row])
