import unittest
import json
import screen as s

rows = json.loads((s.HOME/'sources.json').read_text(encoding='utf8'))
db = s.catalog(rows)


class Review(unittest.TestCase):
    def test_catalog(self):
        self.assertEqual(len(db),21)
        self.assertEqual(s.Counter(r['status'] for r in rows),dict(review=3,hold=13,exclude=2,eval=3))
        for bad in [rows[0],dict(rows[0],train_allowed=True,id='bad'),dict(rows[0],revision='main'),
                    dict(rows[0],license='CC-BY-NC-4.0'),dict(rows[-1],status='review')]:
            with self.assertRaises(ValueError):
                s.catalog([bad] if bad is not rows[0] else [bad,bad])

    def test_ties(self):
        src = db['huggingfaceh4/ultrafeedback_binarized']
        decisions = [s.inspect(src,dict(score_chosen=a,score_rejected=b))
                     for a,b in [(8.5,8.5),(6,7),(9,7),(True,1),(float('nan'),5)]]
        self.assertEqual(decisions,['tie','reversed','hold','invalid_score','invalid_score'])

    def test_reject(self):
        self.assertEqual(s.inspect(db['m-a-p/coig-cqia'],{'copyright':'暂无版权及作者信息'}),'unknown_rights')
        self.assertEqual(s.inspect(db['openassistant/oasst1'],{'deleted':True}),'unreviewed_or_deleted')
        self.assertEqual(s.inspect(db['nvidia/opencodeinstruct'],{'average_test_score':0.7}),'reported_tests_incomplete')
        self.assertEqual(s.inspect(db['ai-mo/numinamath-tir'],{}),'incomplete_math')
        for r in rows:
            if r['status'] in ('eval','exclude'):
                self.assertEqual(s.inspect(r,{}),r['status'])
