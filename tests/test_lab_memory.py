from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from genesis import training
from lab.memory import cached, history, manage, read


class MemoryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.plan = dict(models=["gru"], widths=[8], rates=[.01], seeds=[1,2],
                         train=dict(steps=4,interval=2,length=4,batch=2), max_jobs=2)

    def run_plan(self, cap, text="abcd"*100, execute=True):
        return manage(self.plan,text,cap,execute,self.root,None)

    def test_caps_and_duplicates(self):
        self.assertEqual(self.run_plan(4,execute=False)["charged"],0)
        first = self.run_plan(4)
        self.assertIsNone(first["winner"])
        self.assertEqual(first["counts"],dict(new=1,defer=1))
        self.assertEqual(self.run_plan(4)["counts"],dict(reuse=1,defer=1))
        self.assertIsNotNone(self.run_plan(8)["winner"])
        with patch.object(training,"train",side_effect=AssertionError()):
            self.assertEqual(self.run_plan(8)["counts"],dict(reuse=2))
            self.assertEqual(self.run_plan(8,"aaaa"*100)["counts"],dict(defer=2))
            self.plan["train"]["steps"]=6
            self.assertEqual(self.run_plan(8)["counts"],dict(defer=2))

    def test_resume_conservative_debit(self):
        train = training.train
        def interrupt(*args,**kwargs):
            train(*args,**kwargs,stop_at=2)
            raise KeyboardInterrupt
        with patch.object(training,"train",interrupt),self.assertRaises(KeyboardInterrupt):
            self.run_plan(4)
        self.assertEqual(read(self.root/"ledger.json")["charged"],4)
        result = self.run_plan(6)
        self.assertEqual(result["counts"],dict(resume=1,defer=1))
        self.assertEqual(result["charged"],6)

    def test_history(self):
        idx = history(self.root)
        self.assertEqual(len(idx),72)
        self.assertTrue(all(cached(item) is not None for item in idx.values()))
        self.assertIsNone(cached(dict(observations=[dict(metric="gate",loss=1)])))
        with self.assertRaises(ValueError):
            cached(dict(observations=[dict(metric="final",loss=i) for i in (1,2)]))

    def test_corruption(self):
        self.run_plan(4)
        next(self.root.rglob("last.pt")).write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.run_plan(8)
