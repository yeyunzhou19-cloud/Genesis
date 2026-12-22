import contextlib
import fcntl
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from genesis import training
from lab.data import sequence
from lab.run import execute


class LabTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        ctx = contextlib.chdir(temp.name)
        ctx.__enter__()
        self.addCleanup(ctx.__exit__, None, None, None)
        self.args = SimpleNamespace(action="run", plan=Path("plan"), corpus=Path("train"),
                                    holdout=Path("id"), ood=Path("ood"))
        self.args.plan.write_text('models=["gru"]\nwidths=[8]\nseeds=[1]\n'
                                  '[train]\nsteps=4\ninterval=2\nbatch=2\nlength=4\n')
        for i, p in enumerate([self.args.corpus, self.args.holdout, self.args.ood]):
            p.write_text(sequence(i, 400 if not i else 65, -1 if i==2 else 1))

    def test_resume(self):
        train = training.train

        def interrupt(*a, **kw):
            train(*a, **kw, stop_at=2)
            raise KeyboardInterrupt

        with patch.object(training, "train", interrupt), self.assertRaises(KeyboardInterrupt):
            execute(self.args)
        root = next(Path("runs/genesis-lab").iterdir())
        out = root/"gru-8/1"
        self.assertTrue((out/"last.pt").exists())
        self.assertFalse((out/"result.json").exists())
        with patch.object(training, "train", wraps=train) as spy:
            execute(self.args)
            self.assertTrue(spy.call_args.kwargs["resume"])
            execute(self.args)
            self.assertEqual(spy.call_count, 1)
        row = json.loads((root/"report.json").read_text())["runs"][0]
        self.assertEqual(row["step"], 4)
        self.assertEqual(row["ood2_metrics"]["n"], 64)
        with (root/"lock").open() as f, self.assertRaises(BlockingIOError):
            fcntl.flock(f, fcntl.LOCK_EX)
            execute(self.args)
        (out/"best.pt").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Changed checkpoint"):
            execute(self.args)

    def test_leak(self):
        self.args.ood = self.args.holdout
        with self.assertRaises(ValueError):
            execute(self.args)

    def test_plan(self):
        self.args.action = "plan"
        execute(self.args)
        self.assertFalse(Path("runs").exists())
