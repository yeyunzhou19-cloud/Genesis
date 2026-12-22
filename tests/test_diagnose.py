import contextlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from lab.diagnose import audit, diagnose, run, score, select


class RaceTests(unittest.TestCase):
    def test_groups_ties_incomplete(self):
        jobs = [(m,8,r) for m in ("gru","ctm") for r in range(3)]
        self.assertEqual(select(jobs,{0:1,1:2,2:3,3:4,4:5,5:5}),[0,1,3,4,5])
        self.assertEqual(select(jobs,{0:1,1:2,2:3}),[0,1,3,4,5])

    def test_late_winner(self):
        plan = dict(models=["gru"], widths=[8], rates=[.01,.02,.03],
                    seeds=[1,2], max_jobs=6, train={})
        data = dict(manifest=dict(plan=plan),curves=[[[a,a],[b,b]] for a,b in [(1,2),(2,3),(3,1)]])
        self.assertEqual(audit(data)["missed"],[("gru",8)])

    def test_faults(self):
        with self.assertRaises(FloatingPointError):
            score([1,float("nan")])
        for error,name in [(MemoryError(),"memory"),(OSError(),"storage"),
                          (ValueError("checkpoint"),"checkpoint"),(Exception(),"unknown")]:
            self.assertEqual(diagnose(error)[0],name)

    def test_failure_and_retry(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
            cfg, corpus = Path("test.toml"),Path("train")
            cfg.write_text('models=["gru"]\nwidths=[8]\nrates=[0.01]\nseeds=[1,2]\n'
                           'max_jobs=2\n[train]\nlength=4\nsteps=4\ninterval=2\nbatch=2\n')
            corpus.write_text("1234"*128)
            with patch("genesis.training.train",side_effect=FloatingPointError()), self.assertRaises(FloatingPointError):
                run(cfg,corpus)
            path = next(Path("runs").rglob("race.json"))
            self.assertEqual(json.loads(path.read_text())["failures"][0]["kind"],"numerical")
            run(cfg,corpus)
            initial = path.read_text()
            with patch("genesis.training.train",side_effect=AssertionError()):
                run(cfg,corpus)
            self.assertEqual(initial,path.read_text())
