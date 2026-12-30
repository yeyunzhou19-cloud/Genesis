import csv,tempfile,unittest
from pathlib import Path
from review06 import forms,check


class Review(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/'forms'
        self.rows={k:[k,'sha','能力','题','答','标准'] for k in '123'}
        forms(self.rows,self.root)
        self.a,self.b=[self.root/(k+'.csv') for k in 'AB']

    def fill(self,path,name):
        with path.open(encoding='utf-8-sig',newline='') as f: lines=list(csv.reader(f))
        for row in lines[1:]:
            row[-3:]=[name,'推荐','已核算']
            if name=='乙':
                if row[0]=='1': row[3]='改题'
                if row[0]=='2': row[-2]='退修'
        with path.open('w',encoding='utf-8-sig',newline='') as f: csv.writer(f).writerows(lines)

    def test_blank(self):
        self.assertEqual(check(self.rows,self.a,self.b)['漏评'],list(self.rows))
        with self.assertRaises(FileExistsError): forms(self.rows,self.root)

    def test_different(self):
        self.fill(self.a,'甲')
        self.fill(self.b,'乙')
        r=check(self.rows,self.a,self.b)
        self.assertEqual((r['版本不符'],r['分歧'],r['一致推荐']),(['1'],['2'],['3']))

    def test_identity(self):
        self.fill(self.a,'Ａ')
        self.fill(self.b,'a')
        with self.assertRaises(ValueError): check(self.rows,self.a,self.b)
