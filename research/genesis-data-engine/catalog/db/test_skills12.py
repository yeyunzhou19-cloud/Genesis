import json,re,unittest
from skills12 import tasks


class Check(unittest.TestCase):
    def test_actions(self):
        rows=[d for d in tasks() if d['skill']=='tool']
        self.assertEqual(len(rows),96)
        for d in rows:
            q=d['prompt'].split('。')[-2] if d['prompt'].endswith('。') else d['prompt'].split('。')[-1]
            if '预订' in q: expected={'unsupported':True}
            elif '2030-' not in q: expected={'ask':'date'}
            else:
                site=re.search(r'..\d馆',q).group()
                date=re.search(r'2030-04-\d\d',q).group()
                expected=dict(tool='hours' if '关门' in q else 'seats',args=dict(site=site,date=date))
            self.assertEqual(json.loads(d['example']),expected)

    def test_ledger(self):
        rows=[d for d in tasks() if d['skill']=='ledger']
        self.assertEqual(len(rows),24)
        for d in rows:
            lines=d['prompt'].splitlines()
            target=lines[-1].split('的最新')[0]
            hits=[line for line in lines if line.startswith(target+' 版本3 ')]
            self.assertEqual(len(hits),1)
            self.assertEqual(hits[0].split('库存')[1],d['example'])
